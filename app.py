import hashlib
import hmac
import logging
import os
import time

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from rag import DocuChat  # noqa: E402  (reads settings from the environment)

st.set_page_config(page_title="DocuChat", page_icon="📄")
log = logging.getLogger("docuchat")


@st.cache_resource
def failed_attempts():
    return []  # shared by all sessions, so a new tab does not reset the limit


@st.cache_resource(show_spinner="Starting DocuChat...")
def engine():
    return DocuChat()


def require_passcode():
    if st.session_state.get("unlocked"):
        return
    expected = os.getenv("APP_PASSCODE", "")
    st.title("DocuChat")
    if not expected:
        st.error("APP_PASSCODE is not set on the server.")
        st.stop()
    with st.form("login"):
        entered = st.text_input("Passcode", type="password")
        submitted = st.form_submit_button("Enter")
    if submitted:
        fails = failed_attempts()
        fails[:] = [t for t in fails if t > time.time() - 300]
        if len(fails) >= 20:
            st.error("Too many wrong attempts. Try again in a few minutes.")
        elif hmac.compare_digest(entered.encode(), expected.encode()):
            st.session_state.unlocked = True
            st.rerun()
        else:
            fails.append(time.time())
            st.error("Wrong passcode.")
    st.stop()


require_passcode()
st.title("DocuChat")
st.caption("Upload a document and ask questions about it. "
           "Document text is processed by Google Gemini and Pinecone.")
state = st.session_state
state.setdefault("messages", [])

upload = st.file_uploader("Document (max 10 MB)", type=["pdf", "docx", "txt"])
if upload:
    data = upload.getvalue()
    digest = hashlib.sha256(upload.name.encode() + data).hexdigest()
    if state.get("digest") != digest:
        try:
            with st.spinner("Reading and indexing..."):
                namespace, count = engine().ingest(upload.name, data)
        except ValueError as e:
            st.error(str(e))
            st.stop()
        except Exception:
            log.exception("ingest failed")
            st.error("Could not process that document. Please try again shortly.")
            st.stop()
        old = state.get("namespace")
        state.update(namespace=namespace, digest=digest, count=count, messages=[])
        if old:
            try:
                engine().forget(old)
            except Exception:
                log.exception("cleanup failed")
    st.success(f"Ready: {upload.name} ({state.count} chunks)")

for role, text in state.messages:
    st.chat_message("user" if role == "human" else "assistant").markdown(text)

ready = bool(upload and state.get("namespace"))
if question := st.chat_input("Ask about your document", disabled=not ready):
    st.chat_message("user").markdown(question)
    try:
        with st.spinner("Thinking..."):
            answer, pages = engine().ask(state.namespace, question, state.messages)
    except Exception:
        log.exception("ask failed")
        st.error("Could not get an answer. Please try again shortly.")
        st.stop()
    if pages:
        answer += "\n\n*Pages searched: " + ", ".join(map(str, pages)) + "*"
    st.chat_message("assistant").markdown(answer)
    state.messages += [("human", question), ("ai", answer)]
