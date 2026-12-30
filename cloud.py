"""Streamlit Community Cloud entry point. Each browser session owns its files."""

import runpy
from tempfile import TemporaryDirectory

import streamlit as st

from db.database import ROOT, workspace

if "_workspace" not in st.session_state:
    st.session_state["_workspace"] = TemporaryDirectory(prefix="meetaction-")
token = workspace.set(st.session_state["_workspace"].name)
try:
    runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
finally:
    workspace.reset(token)
