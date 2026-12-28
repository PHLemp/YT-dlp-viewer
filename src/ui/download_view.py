"""Download view: live panel of background download jobs."""

import os
from datetime import datetime

import streamlit as st

from ..config import DownloadConfig
from ..downloader import AGE_RESTRICTED, COOKIES_FAILED, FORMAT_UNAVAILABLE
from ..jobs import AWAITING, DONE, DOWNLOADING, ERROR_YTDLP_MISSING, FAILED, NEW_COPY, PARTIAL, PREPARING, Job
from ..utils import open_folder
from .actions import render_relaunch
from .i18n import get_t
from .navigation import open_playlist
from .playlist_labels import copy_label
from .state import get_manager


def render_jobs(cfg: DownloadConfig) -> None:
    """
    Render the download queue. While jobs are active the panel refreshes
    itself every second (fragment) without rerunning the whole page.
    *cfg* is the current Download page configuration (used by "Relaunch").
    """
    if get_manager().has_active():
        _jobs_live(cfg)
    else:
        _jobs_panel(cfg)


@st.fragment(run_every=1.0)
def _jobs_live(cfg: DownloadConfig) -> None:
    _jobs_panel(cfg)
    if not get_manager().has_active():
        st.rerun()  # full rerun: refresh the history and stop polling


def _jobs_panel(cfg: DownloadConfig) -> None:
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
        _render_job(job, cfg, t)


def render_error_hints(kinds: set[str] | list[str], use_cookies: bool, browser: str, t: dict) -> None:
    """Explain errors the user can fix (age restriction, unreadable browser cookies, format not available)."""
    if COOKIES_FAILED in kinds:
        st.error(t["cookies_failed_hint"].format(browser=browser.capitalize()))
    elif AGE_RESTRICTED in kinds:
        key = "age_restricted_cookies_hint" if use_cookies else "age_restricted_hint"
        st.info(t[key].format(browser=browser.capitalize()))
    if FORMAT_UNAVAILABLE in kinds:
        st.info(t["format_unavailable_hint"])


def render_outcome(status: str, summary: dict, cfg: DownloadConfig, key: str, t: dict) -> None:
    """
    Playlist counters, error message, fix hints and error list of a job, from
    :meth:`Job.summary` (live in the queue, or as saved in the history).
    """
    playlist = summary.get("playlist")
    errors = summary.get("errors") or []
    if playlist and (playlist["ok"] + playlist["skipped"] + playlist["unavailable"] + playlist["failed"]):
        st.caption(t["playlist_counts"].format(
            ok=playlist["ok"], skipped=playlist["skipped"],
            unavailable=playlist["unavailable"], failed=playlist["failed"],
        ))
    if playlist and playlist["rate_limited"]:
        st.warning(t["playlist_rate_limited"])

    error = summary.get("error")
    if error == ERROR_YTDLP_MISSING:
        st.error(t["ytdlp_missing_err"])
    elif error:
        st.error(t["process_error"].format(error=error))
    elif status == FAILED:
        # A video skipped for its format makes yt-dlp exit with 0: the hint below explains it
        if FORMAT_UNAVAILABLE not in (summary.get("error_kinds") or []):
            st.error(t["dl_error"].format(code=summary.get("returncode")))
        if errors and not playlist:
            st.code(errors[-1], language="text")
    elif status == PARTIAL and not (playlist and playlist["rate_limited"]):
        st.warning(t["playlist_partial"])
    render_error_hints(summary.get("error_kinds") or [], cfg.use_cookies, cfg.cookies_browser, t)
    if summary.get("fallback_exts"):
        st.warning(t["container_fallback_hint"].format(exts=", ".join(summary["fallback_exts"])))

    if playlist and errors:
        with st.expander(t["playlist_errors_expander"].format(n=len(errors)), key=key):
            st.code("\n".join(errors), language="text")


def _render_destination_choice(job: Job, t: dict) -> None:
    """Several local copies of the playlist: ask which one to download into."""
    st.info(t["dest_question"])
    options = [*job.destinations, NEW_COPY]
    choice = st.radio(
        t["dest_label"], options, key=f"dest_{job.id}", label_visibility="collapsed",
        format_func=lambda folder: copy_label(folder, t) if folder else t["dest_new_copy"],
    )
    if st.button(t["dest_confirm_btn"], key=f"destok_{job.id}", type="primary"):
        get_manager().choose_destination(job.id, choice)
        st.rerun()


def _render_job(job: Job, cfg: DownloadConfig, t: dict) -> None:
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
            else:
                if job.status in (DONE, PARTIAL) and os.path.isdir(job.output_dir):
                    if st.button(t["open_folder_btn"], key=f"jobopen_{job.id}", help=job.output_dir, width="stretch"):
                        open_folder(job.output_dir)
                if job.url.startswith(("http://", "https://")):
                    render_relaunch(job.url, job.cfg, cfg, job.error_kinds, f"jobrelaunch_{job.id}", t,
                                    playlist_dir=job.playlist_dir)
            if job.playlist_dir and os.path.isdir(job.playlist_dir):
                if st.button(t["job_open_playlist_btn"], key=f"jobpl_{job.id}", width="stretch"):
                    open_playlist(job.playlist_dir)

        playlist = job.playlist
        if job.status == AWAITING:
            _render_destination_choice(job, t)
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

        render_outcome(job.status, job.summary(), job.cfg, f"joberrors_{job.id}", t)

        if job.cmd or job.log:
            with st.expander(t["job_log_expander"], key=f"joblog_{job.id}"):
                if job.cmd:
                    st.caption(t["expander_cmd"])
                    st.code(" ".join(job.cmd), language="bash")
                if job.log:
                    st.code(job.log_tail(60), language="text")
