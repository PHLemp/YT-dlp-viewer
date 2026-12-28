import json

from src.config import DownloadConfig
from src.playlist import (
    DONE,
    FILE_MISSING,
    MISSING,
    OUTDATED,
    REMOVED,
    UNAVAILABLE,
    load_playlist,
    match_files,
    merge_online,
    change_pending,
    default_change,
    default_change_impact,
    format_choices,
    is_custom,
    new_playlist,
    pending_changes,
    prune_changes,
    save_playlist,
    set_defaults,
    set_item_settings,
    undo_changes,
    undo_default_change,
)


def _info(*entries, pid="PL1"):
    return {
        "_type": "playlist", "id": pid, "title": "List", "extractor_key": "YoutubeTab",
        "webpage_url": f"https://www.youtube.com/playlist?list={pid}",
        "entries": [{"id": vid, "ie_key": "Youtube", "title": title} for vid, title in entries],
    }


def test_merge_online_adds_marks_removed_and_renames(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(), _info(("a", "A"), ("b", "B")))
    pl.items["youtube b"].state, pl.items["youtube b"].file = DONE, "B.mp4"
    summary = merge_online(pl, _info(("c", "C"), ("a", "A2"), ("x", "[Private video]")))
    assert (summary.added, summary.removed, summary.renamed, summary.total) == (2, 1, 1, 3)
    assert [i.id for i in pl.ordered()] == ["c", "a", "x", "b"]   # removed ones last
    assert pl.items["youtube b"].online == REMOVED and pl.items["youtube b"].file == "B.mp4"
    assert pl.items["youtube x"].state == UNAVAILABLE
    assert (pl.playlist_id, pl.identity) == ("PL1", ("youtubetab", "PL1"))


def test_states_follow_settings_and_disk(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(video_container="mp4", quality="720p"), _info(("a", "A")))
    item = pl.items["youtube a"]
    item.state, item.file = DONE, "A.mp4"
    item.downloaded_with = {"format": "mp4", "quality": "720p"}
    pl.refresh_files()
    assert pl.state_of(item) == FILE_MISSING
    (tmp_path / "A.mp4").touch()
    pl.refresh_files()
    assert pl.state_of(item) == DONE
    item.format = "mp3"                     # another kind: default audio quality, file outdated
    assert pl.effective(item) == ("mp3", "vbr0")
    assert pl.state_of(item) == OUTDATED


def test_item_config_combines_app_and_playlist_settings(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(embed_thumbnail=True))
    base = DownloadConfig(output_dir="elsewhere", use_cookies=True, embed_thumbnail=False, no_playlist=False)
    cfg = pl.item_config(base, "m4a", "cbr192")
    assert (cfg.mode, cfg.audio_format, cfg.audio_quality, cfg.final_ext) == ("audio", "m4a", "192K", "m4a")
    assert cfg.output_dir == str(tmp_path) and cfg.use_cookies and cfg.embed_thumbnail and cfg.no_playlist


def test_same_titles_get_the_id_in_their_file_name(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(), _info(("a", "Song"), ("b", "song"), ("c", "Other")))
    pl.items["youtube c"].format = "mp3"
    groups = pl.download_groups(["youtube c", "youtube a", "youtube b"])
    assert groups == [
        (("mp4", "best", True), ["youtube a", "youtube b"]),
        (("mp3", "vbr0", False), ["youtube c"]),
    ]


def test_manifest_round_trip_and_corrupt_backup(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="opus"), _info(("a", "Ä")))
    pl.alias = "Mine"
    save_playlist(pl)
    loaded = load_playlist(tmp_path)
    assert loaded.to_dict() == pl.to_dict()
    assert (loaded.default_format, loaded.name) == ("opus", "Mine")

    (tmp_path / "yt-dlp-playlist.json").write_text("{oops", encoding="utf-8")
    assert load_playlist(tmp_path) is None
    assert len(list(tmp_path.glob("yt-dlp-playlist.corrupt-*.json"))) == 1


def test_invalid_item_values_fall_back_to_defaults(tmp_path):
    data = {"items": [
        {"key": "youtube a", "id": "a", "state": "weird", "format": "exe", "size": "big"},
        {"id": "no-key"},
    ]}
    (tmp_path / "yt-dlp-playlist.json").write_text(json.dumps(data), encoding="utf-8")
    pl = load_playlist(tmp_path)
    item = pl.items["youtube a"]
    assert (item.state, item.format, item.size, len(pl.items)) == (MISSING, None, None, 1)


def test_match_files_links_old_numbered_files_by_title(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(), _info(("a", 'What? "Live"'), ("b", "Gone"), ("c", "[Deleted video]")))
    for key in pl.items:
        pl.items[key].state = DONE
    (tmp_path / "01 - What？ ＂Live＂.mp4").touch()
    (tmp_path / "07 - Unknown.mp3").touch()
    untracked = match_files(pl)
    assert pl.items["youtube a"].file == "01 - What？ ＂Live＂.mp4"
    assert pl.items["youtube b"].file == "" and pl.items["youtube b"].state == DONE
    assert pl.items["youtube c"].state == UNAVAILABLE
    assert untracked == ["07 - Unknown.mp3"]


def test_changes_remember_the_settings_before_the_first_edit(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="mp3", audio_quality="2"),
                      _info(("a", "A"), ("b", "B"), ("c", "C")))
    mp3 = {"format": "mp3", "quality": "vbr2"}
    set_item_settings(pl, "youtube a", fmt="m4a")
    set_item_settings(pl, "youtube a", quality="cbr320")              # second change: same "before"
    assert pl.items["youtube a"].previous == mp3
    set_item_settings(pl, "youtube b", fmt="mp4")
    set_item_settings(pl, "youtube b", fmt="mp3")                     # back to the start: nothing pending
    assert pl.items["youtube b"].previous is None
    set_item_settings(pl, "youtube c", fmt="opus")
    assert [i.id for i in pending_changes(pl)] == ["a", "c"]
    undo_changes(pl, ["youtube a"])
    assert pl.effective(pl.items["youtube a"]) == ("mp3", "vbr2") and pl.items["youtube a"].previous is None
    assert [i.id for i in pending_changes(pl)] == ["c"]


def _downloaded(pl, *keys):
    for key in keys:
        item = pl.items[key]
        fmt, quality = pl.effective(item)
        item.state, item.file = DONE, f"{item.id}.{fmt}"
        item.downloaded_with = {"format": fmt, "quality": quality}


def test_a_default_change_is_one_change_and_undoing_it_restores_the_default(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="mp3", audio_quality="2"),
                      _info(("a", "A"), ("b", "B"), ("c", "C")))
    _downloaded(pl, "youtube a", "youtube b")
    set_item_settings(pl, "youtube c", fmt="mp4")                     # c has its own setting
    set_defaults(pl, "m4a", "vbr2", {})
    before, after, keys = default_change(pl)
    assert (before, after, keys) == ({"format": "mp3", "quality": "vbr2"}, {"format": "m4a", "quality": "vbr2"},
                                     ["youtube a", "youtube b"])
    assert all(change_pending(pl, pl.items[k]) for k in keys)
    assert not any(is_custom(pl.items[k]) for k in keys)              # ✏️ but no 📌
    assert [i.id for i in pending_changes(pl)] == ["c"]               # listed on its own

    undo_default_change(pl)
    assert (pl.default_format, pl.previous_defaults, default_change(pl)) == ("mp3", None, None)
    assert [is_custom(pl.items[k]) for k in ("youtube a", "youtube b")] == [False, False]
    assert not any(change_pending(pl, pl.items[k]) for k in ("youtube a", "youtube b"))


def test_new_default_only_for_videos_not_downloaded(tmp_path):
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="mp3", audio_quality="2"),
                      _info(("a", "A"), ("b", "B")))
    _downloaded(pl, "youtube a")
    assert default_change_impact(pl, "m4a", "vbr2") == ["youtube a"]
    set_defaults(pl, "m4a", "vbr2", {}, keep_downloaded=True)
    a, b = pl.items["youtube a"], pl.items["youtube b"]
    assert is_custom(a) and pl.effective(a) == ("mp3", "vbr2") and not change_pending(pl, a)   # 📌 only
    assert not is_custom(b) and pl.effective(b) == ("m4a", "vbr2") and change_pending(pl, b)   # ✏️ only
    _downloaded(pl, "youtube b")
    prune_changes(pl)
    assert pl.previous_defaults is None                               # nothing left to validate


def test_overrides_equal_to_the_new_default_are_dropped_and_matching_files_are_not_pending(tmp_path):
    # State reached by changing the default from mp3 to m4a, then undoing the change on every item
    pl = new_playlist(tmp_path, DownloadConfig(mode="audio", audio_format="m4a", audio_quality="2"),
                      _info(("a", "A"), ("b", "B")))
    for key, previous in (("youtube a", None), ("youtube b", {"format": "mp4", "quality": "best"})):
        item = pl.items[key]
        item.format, item.previous, item.state = "mp3", previous, DONE
        item.downloaded_with = {"format": "mp3", "quality": "vbr2"}
    assert pending_changes(pl) == []          # b's file is already mp3: nothing to do

    set_defaults(pl, "mp3", "vbr2", {})
    assert [(i.format, i.quality) for i in pl.items.values()] == [(None, None), (None, None)]
    assert pending_changes(pl) == []


def test_formats_no_longer_offered_still_load(tmp_path):
    """aac becomes m4a (same .m4a file, nothing to download again); vorbis stays valid."""
    done = {"state": "done", "downloaded_with": {"format": "aac", "quality": "vbr2"}}
    data = {
        "defaults": {"format": "aac", "quality": "vbr2"}, "previous_defaults": {"format": "aac", "quality": "vbr0"},
        "items": [
            {"key": "youtube a", "id": "a", "file": "A.m4a", **done},
            {"key": "youtube b", "id": "b", "format": "vorbis", "file": "B.ogg",
             "state": "done", "downloaded_with": {"format": "vorbis", "quality": "vbr2"}},
        ],
    }
    (tmp_path / "yt-dlp-playlist.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "A.m4a").touch()
    (tmp_path / "B.ogg").touch()
    pl = load_playlist(tmp_path)
    pl.refresh_files()
    a, b = pl.items["youtube a"], pl.items["youtube b"]
    assert (pl.default_format, pl.previous_defaults["format"], a.downloaded_with["format"]) == ("m4a", "m4a", "m4a")
    assert pl.state_of(a) == DONE and pl.state_of(b) == DONE
    assert pl.effective(b) == ("vorbis", "vbr2")
    assert "vorbis" not in format_choices("mp3") and format_choices("vorbis")[-1] == "vorbis"
