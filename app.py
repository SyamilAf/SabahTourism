# =============================================================================
# Group <No.> - Big Data Analytics Assignment (KP44702)
# Topic 10: Tourism Analytics in Sabah
# Members: <Name 1 (Matric)>, <Name 2 (Matric)>, <Name 3 (Matric)>, <Name 4 (Matric)>
#
# WEBSITE:                  python -m streamlit run app.py
# BACKEND (data loading):   python manage.py --help
# =============================================================================
"""Sabah Tourism Analytics - public website."""
import logging

import streamlit as st

from src import pipeline, scheduler, ui

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title="Sabah Tourism Analytics", page_icon="🌴", layout="wide",
                   initial_sidebar_state="collapsed")


@st.cache_resource
def _backend():
    """Runs once per server: prepare the database and start the automatic monthly update (invisible to visitors)."""
    pipeline.ensure_seeded()
    return scheduler.start_background_scheduler()


_backend()
ui.inject_css()
st.logo("static/logo.svg", size="large", link=None)

pages = [
    st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
    st.Page("views/visitors.py", title="Visitors", icon=":material/public:"),
    st.Page("views/trends.py", title="Trends", icon=":material/show_chart:"),
    st.Page("views/hotels.py", title="Hotels", icon=":material/hotel:"),
    st.Page("views/search.py", title="Search trends", icon=":material/travel_explore:"),
    st.Page("views/outlook.py", title="Outlook", icon=":material/insights:"),
    st.Page("views/about.py", title="About", icon=":material/info:"),
]
st.navigation(pages, position="top").run()
