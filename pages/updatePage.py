import os
import streamlit as st

from utils.auth_utils import check_permission, require_permission
from utils.render_utils import render_markdown
from utils.multi_func import rich_markdown
from utils.audit import audit
from services.question_services import update_question, get_question_by_id, move_to_recycle_bin
from tools.exam_type_utils import (
    QUESTION_TYPES,
    KNOWLEDGE_MODULES,
    detect_question_type,
    str_to_knowledge_modules,
)

# =========================
# 图片存储配置
# =========================
IMAGE_DIR = "static/images/questions"
os.makedirs(IMAGE_DIR, exist_ok=True)


def fill_analysis_empty(analysis_key):
    st.session_state[analysis_key] = "暂无"


def update():
    # ===== 权限校验 =====
    require_permission("update")

    if "show_delete_dialog" not in st.session_state:
        st.session_state.show_delete_dialog = False

    col_title, col_qid = st.columns(2)
    with col_title:
        st.title("试题更新")
    with col_qid:
        # 从 session_state 读取外部传入的初始 qid
        qid = st.session_state.get("update_qid", 0)
        # 显示数字输入框，并捕获用户修改后的值
        qid = st.number_input(
            "被修改题目编号",
            min_value=0,
            value=qid,
            step=1,
            key="update_qid_input"
        )
        # 将最新值同步回 session_state
        st.session_state["update_qid"] = qid

    qInfo = get_question_by_id(qid)

    if qid == None:
        st.error("请输入更新题目ID")
    else:
        if not qInfo:
            st.error("题目不存在")
        else:
            if qInfo["isInRecycleBin"]:
                st.warning(f"当前更新题目ID: {qid} 已在回收站中")
            else:
                st.success(f"当前更新题目ID: {qid}")

            ori_content = qInfo["content"]
            ori_answer = qInfo["answer"]
            ori_analysis = qInfo["analysis"]
            ori_source = qInfo["source"]
            ori_analysis_source = qInfo["analysis_source"]
            ori_year = qInfo["year"]
            ori_paper_type = qInfo["paper_type"]
            ori_question_no = qInfo["question_no"]
            ori_question_type = qInfo["question_type"]
            ori_knowledge_modules = str_to_knowledge_modules(qInfo["knowledge_modules"])

    if qid != None and qInfo:
        # =========================
        # Markdown 编辑 + 实时预览
        # =========================

        rich_markdown(IMAGE_DIR, False, qid)

        col_edit, col_preview = st.columns(2)

        with col_edit:

            content = st.text_area(
                "试题内容",
                value=ori_content,
                height=220,
            )

            answer = st.text_area(
                "答案",
                height=120,
                value=ori_answer
            )

            analysis_key = f"update_analysis_{qid}"
            if analysis_key not in st.session_state:
                st.session_state[analysis_key] = ori_analysis or ""
            analysis = st.text_area(
                "解析",
                height=180,
                key=analysis_key,
            )
            st.button(
                "填入“暂无”",
                key=f"update_fill_analysis_{qid}",
                on_click=fill_analysis_empty,
                args=(analysis_key,),
            )

            year = st.number_input("年份", min_value=1949, max_value=2050, step=1, value=ori_year)
            paper_type = st.text_input("卷种",
                value=ori_paper_type)
            question_no = st.text_input("题号", value=ori_question_no)

            # 题型
            type_options = ["（未选择）"] + QUESTION_TYPES
            ori_qt_idx = type_options.index(ori_question_type) if ori_question_type in type_options else 0
            question_type_sel = st.selectbox("题型", options=type_options, index=ori_qt_idx)
            question_type = None if question_type_sel == "（未选择）" else question_type_sel

            # 知识模块（过滤掉数据库中已失效的值，避免 default 不在 options 内报错）
            default_km = [km for km in ori_knowledge_modules if km in KNOWLEDGE_MODULES]
            knowledge_modules = st.multiselect(
                "知识模块",
                options=KNOWLEDGE_MODULES,
                default=default_km,
                placeholder="可多选",
            )

            source = st.text_input("题目来源", value=ori_source)
            analysis_source = st.text_input("解析来源", value=ori_analysis_source)

        with col_preview:
            st.subheader("👀 实时预览")

            if content.strip():
                st.markdown("### 题目内容")
                render_markdown(content)

            if answer.strip():
                st.markdown("### 答案")
                render_markdown(answer)

            if analysis.strip():
                st.markdown("### 解析")
                render_markdown(analysis)

            if not (content.strip() or answer.strip() or analysis.strip()):
                st.info("开始输入后，这里会实时预览 Markdown 内容")

        st.divider()

        role = st.session_state["role"]
        col1, col2, col3 = st.columns([3, 1, 1])  # 使用三列布局，左侧和右侧放按钮

        with col1:
            # =========================
            # 提交试题
            # =========================
            if st.button("提交试题", type="primary"):
                if not content.strip():
                    st.error("❌ 题目内容不能为空")
                    return

                update_question(
                    qid=qid,
                    content=content,
                    answer=answer,
                    analysis=analysis,
                    source=source,
                    analysis_source=analysis_source,
                    year=year,
                    paper_type=paper_type,
                    question_no=question_no,
                    question_type=question_type,
                    knowledge_modules=knowledge_modules,
                )

                audit("update_question", {
                    "qid": qid, "year": year, "paper_type": paper_type,
                    "question_no": question_no,
                })
                st.success("🎉 试题上传成功")

        with col2:
            # ============
            # 留空
            # ============
            st.empty()

        with col3:
            # ==================
            # 删除试题
            # ==================
            if st.button("删除试题",
                         type="secondary",
                         disabled=not check_permission("delete")):
                st.session_state.show_delete_dialog = True

        # =========================
        # 删除确认对话框
        # =========================
        if st.session_state.get("show_delete_dialog", False):
            delete_confirm_dialog(qid)


# =========================
# 删除确认对话框函数
# =========================
@st.dialog("确认删除", width="small")
def delete_confirm_dialog(qid):
    st.warning(f"⚠️ 确定要删除题目 ID {qid} 吗？（将移动到回收站）")

    col_confirm1, col_confirm2 = st.columns(2)

    with col_confirm1:
        if st.button("确定", type="primary", use_container_width=True):
            try:
                move_to_recycle_bin(qid)
                audit("delete_question", {"qid": qid})
                st.success(f"✅ 题目 ID {qid} 已成功移至回收站")
                st.session_state.show_delete_dialog = False
                st.rerun()
            except Exception as e:
                st.error(f"❌ 删除失败：{str(e)}")

    with col_confirm2:
        if st.button("取消", type="secondary", use_container_width=True):
            st.session_state.show_delete_dialog = False
            st.rerun()
