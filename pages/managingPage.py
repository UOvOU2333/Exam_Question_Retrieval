import streamlit as st
import streamlit_antd_components as sac

from pages.authPage import login
from pages.recycleBinPage import recycle_bin
from pages.uploadPage import upload
from pages.updatePage import update
from pages.userManagePage import user_manage
from pages.noteTypeManagingPage import note_type_management
from pages.knowledgeBaseManagePage import knowledge_base_manage
from pages.exportPage import export
from pages.paperTypeBatchChangePage import paper_type_batch_change
from utils.navbar_utils import navbar, info_update
from utils.auth_utils import check_permission
from utils.audit import log_startup


st.set_page_config(
    page_title="Exam Question Retrieval System",
    layout="wide"
)


def main():
    log_startup("managing")

    # Sidebar navigation
    with st.sidebar:
        navbar("managingPage")
        info_update()
        st.title("题库系统")
        selected = sac.menu(
            items=[
                sac.MenuItem('试题更新', icon='pencil'),
                sac.MenuItem('试题上传', icon='upload'),
                sac.MenuItem('录题助手', icon='robot'),
                sac.MenuItem('试卷导出', icon='download'),
                sac.MenuItem('卷种变更', icon='arrow-left-right'),
                sac.MenuItem('备注管理', icon='tags'),
                sac.MenuItem('知识库管理', icon='book'),
                sac.MenuItem('用户管理', icon='people'),
                sac.MenuItem('用户中心', icon='person'),
                sac.MenuItem('回收站', icon='recycle'),
        ],
            open_all=True
        )

    # Page Routing
    if selected == '用户中心':
        login()

    elif selected == '试题上传':
        if not check_permission("upload"):
            st.error("无权限访问")
        else:
            upload()

    elif selected == '录题助手':
        if not check_permission("record_agent"):
            st.error("无权限访问")
        else:
            from pages.recordAgentPage import record_agent_page
            record_agent_page()

    elif selected == '试题更新':
        if not check_permission("update"):
            st.error("无权限访问")
        else:
            update()

    elif selected == '试卷导出':
        if not check_permission("export"):
            st.error("无权限访问")
        else:
            export()

    elif selected == '卷种变更':
        if not check_permission("paper_type_change"):
            st.error("无权限访问")
        else:
            paper_type_batch_change()

    elif selected == '用户管理':
        if not check_permission("user_manage"):
            st.error("无权限访问")
        else:
            user_manage()

    elif selected == '备注管理':
        if not check_permission("note_type_manage"):
            st.error("无权限访问")
        else:
            note_type_management()

    elif selected == '知识库管理':
        if not check_permission("kb_manage"):
            st.error("无权限访问")
        else:
            knowledge_base_manage()

    elif selected == '回收站':
        if not check_permission("recycle_bin"):
            st.error("无权限访问")
        else:
            recycle_bin()


if __name__ == "__main__":
    main()
