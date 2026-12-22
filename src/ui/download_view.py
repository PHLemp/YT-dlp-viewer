"""Download view: live panel of background download jobs."""

import os
from datetime import datetime

import streamlit as st

from ..downloader import AGE_RESTRICTED, COOKIES_FAILED
from ..jobs import DONE, DOWNLOADING, ERROR_YTDLP_MISSING, FAILED, PARTIAL, PREPARING, Job
from ..utils import open_folder
from .i18n import get_t
from .state import get_manager


def render_jobs() -> None:
    """
    Render the download queue. While jobs are active the panel refreshes
    itself every second (fragment) without rerunning the whole page.
    """
    if get_manager().has_active():
        _jobs_live()
    else:
        _jobs_panel()


@st.fragment(run_every=1.0)
def _jobs_live() -> None:
    _jobs_panel()
    if not get_manager().has_active():
        st.rerun()  # full rerun: refresh the history and stop polling


def _jobs_panel() -> None:
    manager = get_manager()
    jobs = manager.jobs()
    if not jobs:
        return
    t = get_t()

    col_h, col_clr = st.columns([5, 1])
    col_h.subheader(t["jobs_header"])
    if any(not job.active for job in jobs):
        if col_clr.button(t["jobs_clear_btn"], key="jobs_clear", width="stretch"):
            manager.clear_finished()
            st.rerun()

    for job in jobs:
        _render_job(job, t)


def render_error_hints(kinds: set[str], use_cookies: bool, browser: str, t: dict) -> None:
    """Explain errors the user can fix (age restriction, unreadable browser cookies)."""
    if COOKIES_FAILED in kinds:
        st.error(t["cookies_failed_hint"].format(browser=browser.capitalize()))
    elif AGE_RESTRICTED in kinds:
        key = "age_restricted_cookies_hint" if use_cookies else "age_restricted_hint"
        st.info(t[key].format(browser=browser.capitalize()))


def _render_job(job: Job, t: dict) -> None:
    manager = get_manager()
    with st.container(border=True, key=f"job_{job.id}"):
        col_main, col_btn = st.columns([5, 1])
        with col_main:
            st.markdown(f"**{t[f'job_status_{job.status}']}** — {(job.title or job.url)[:90]}")
            if job.title and job.title != job.url:
                st.caption(job.url)
            if job.playlist_name:
                st.caption(t["playlist_folder_info"].format(name=job.playlist_name))

        with col_btn:
            if job.active:
                if st.button(t["job_cancel_btn"], key=f"cancel_{job.id}", width="stretch"):
                    manager.cancel(job.id)
                    st.rerun()
            elif job.status in (DONE, PARTIAL) and os.path.isdir(job.output_dir):
                if st.button(t["open_folder_btn"], key=f"jobopen_{job.id}", help=job.output_dir, width="stretch"):
                    open_folder(job.output_dir)

        playlist = job.playlist
        if job.status == PREPARING and job.waiting_slot:
            st.caption(t["playlist_waiting"])

        if job.status == DOWNLOADING:
            pct = job.progress or 0.0
            if playlist is not None and playlist.total:
                overall = playlist.overall_percent(pct)
                st.progress(min(int(overall), 100), text=t["playlist_progress"].format(
                    current=playlist.current, total=playlist.total, pct=overall,
                ))
                if playlist.current_title:
                    st.caption(t["playlist_current"].format(title=playlist.current_title[:120]))
            if job.pause_until is not None:
                remaining = max(0, int((job.pause_until - datetime.now()).total_seconds()))
                st.info(t["pace_cooldown"].format(s=remaining))
            elif job.pace:
                st.caption(t[f"pace_{job.pace}"].format(n=job.hourly_count))
            if job.site_wait_until is not None:
                remaining = max(0, int((job.site_wait_until - datetime.now()).total_seconds()))
                st.caption(t["site_wait"].format(s=remaining))
            st.progress(min(int(pct), 100), text=f"{pct:.1f} %")
            if job.log:
                st.caption(job.log[-1][:200])

        if playlist is not None and playlist.finished:
            st.caption(t["playlist_counts"].format(
                ok=playlist.ok, skipped=playlist.skipped,
                unavailable=playlist.unavailable, failed=playlist.failed,
            ))
        if playlist is not None and playlist.rate_limited:
            st.warning(t["playlist_rate_limited"])

        if job.error == ERROR_YTDLP_MISSING:
            st.error(t["ytdlp_missing_err"])
        elif job.error:
            st.error(t["process_error"].format(error=job.error))
        elif job.status == FAILED:
            st.error(t["dl_error"].format(code=job.returncode))
        elif job.status == PARTIAL and not playlist.rate_limited:
            st.warning(t["playlist_partial"])
        render_error_hints(job.error_kinds, job.cfg.use_cookies, job.cfg.cookies_browser, t)

        if playlist is not None and playlist.errors:
            with st.expander(
                t["playlist_errors_expander"].format(n=len(playlist.errors)),
                key=f"joberrors_{job.id}",
            ):
                st.code("\n".join(playlist.errors), language="text")

        if job.cmd or job.log:
            with st.expander(t["job_log_expander"], key=f"joblog_{job.id}"):
                if job.cmd:
                    st.caption(t["expander_cmd"])
                    st.code(" ".join(job.cmd), language="bash")
                if job.log:
                    st.code(job.log_tail(60), language="text")
