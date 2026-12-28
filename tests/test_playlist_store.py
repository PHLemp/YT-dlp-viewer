import time

from src.config import DownloadConfig
from src.legacy import convert_legacy, is_legacy_folder, parse_archive_name
from src.playlist import DONE, load_playlist, save_playlist
from src.playlist_store import PlaylistStore, new_folder
from src.playlist_sync import ERROR_OTHER_PLAYLIST, PlaylistSyncer


def _info(ids, pid="PL1"):
    return {
        "_type": "playlist", "id": pid, "title": "List", "extractor_key": "YoutubeTab",
        "webpage_url": f"https://www.youtube.com/playlist?list={pid}",
        "entries": [{"id": v, "ie_key": "Youtube", "title": f"T {v}"} for v in ids],
    }


def test_parse_archive_name():
    assert parse_archive_name(".yt-dlp-archive-audio-2-mp3.txt") == ("mp3", "vbr2")
    assert parse_archive_name(".yt-dlp-archive-audio-m4a.txt") == ("m4a", "vbr0")   # older name; aac also gave .m4a
    assert parse_archive_name(".yt-dlp-archive-audio-0-ogg.txt") == ("vorbis", "vbr0")   # format no longer offered
    assert parse_archive_name(".yt-dlp-archive-video-720p-mkv.txt") == ("mkv", "720p")
    assert parse_archive_name(".yt-dlp-archive-video-mp4.txt") == ("mp4", "best")
    assert parse_archive_name("notes.txt") is None


def test_convert_uses_the_most_complete_archive_as_defaults(tmp_path):
    (tmp_path / ".yt-dlp-archive-audio-2-mp3.txt").write_text("youtube a\nyoutube b\n", encoding="utf-8")
    (tmp_path / ".yt-dlp-archive-video-best-mp4.txt").write_text("youtube c\n", encoding="utf-8")
    assert is_legacy_folder(tmp_path)
    pl = convert_legacy(tmp_path, DownloadConfig())
    assert (pl.default_format, pl.default_quality, pl.title) == ("mp3", "vbr2", tmp_path.name)
    assert {k: (i.state, i.downloaded_with["format"]) for k, i in pl.items.items()} == {
        "youtube a": (DONE, "mp3"), "youtube b": (DONE, "mp3"), "youtube c": (DONE, "mp4"),
    }
    save_playlist(pl)
    assert not is_legacy_folder(tmp_path)


def test_store_registers_finds_copies_and_reloads_external_changes(tmp_path):
    store = PlaylistStore(tmp_path / "playlists.json")
    root = tmp_path / "dl"
    store.create(root / "List", DownloadConfig(), _info(["a"]))
    old = root / "Old"
    old.mkdir()
    (old / ".yt-dlp-archive-video-mp4.txt").write_text("youtube a\n", encoding="utf-8")

    other = PlaylistStore(tmp_path / "playlists.json")          # next app start
    assert [e["path"] for e in other.known()] == [str(root / "List")]
    assert other.scan([root]) == [str(old)]
    assert other.find_copies("YoutubeTab", "PL1") == [str(root / "List")]

    version = other.version(root / "List")
    time.sleep(0.05)
    pl = load_playlist(root / "List")
    pl.alias = "Edited elsewhere"
    save_playlist(pl)
    assert other.read(root / "List", lambda p: p.name) == "Edited elsewhere"
    assert other.version(root / "List") > version


def test_two_app_instances_sharing_the_index_keep_each_other_playlists(tmp_path):
    index = tmp_path / "playlists.json"
    first, second = PlaylistStore(index), PlaylistStore(index)   # both started before any playlist
    first.create(tmp_path / "One", DownloadConfig(), _info(["a"], pid="PL1"))
    second.create(tmp_path / "Two", DownloadConfig(), _info(["b"], pid="PL2"))
    first.forget(tmp_path / "Two")
    first.mark_used(tmp_path / "One")          # saving again must not bring "Two" back
    restarted = PlaylistStore(index)
    assert [e["path"] for e in restarted.known()] == [str(tmp_path / "One")]


def test_new_folder_avoids_names_already_used(tmp_path):
    assert new_folder(tmp_path, "A/B") == tmp_path / "A B"
    (tmp_path / "A B").mkdir()
    assert new_folder(tmp_path, "A/B") == tmp_path / "A B"          # empty folder is reused
    (tmp_path / "A B" / "x.txt").touch()
    assert new_folder(tmp_path, "A/B") == tmp_path / "A B (2)"


def _wait(syncer, folder):
    deadline = time.monotonic() + 5
    while syncer.status(folder).running:
        assert time.monotonic() < deadline
        time.sleep(0.02)
    return syncer.status(folder)


def test_syncer_merges_in_background_and_refuses_another_playlist(tmp_path):
    store = PlaylistStore(tmp_path / "playlists.json")
    folder = tmp_path / "List"
    store.create(folder, DownloadConfig(), _info(["a"]))
    listing = {"info": _info(["a", "b"])}
    syncer = PlaylistSyncer(store, fetcher=lambda url, cfg: (listing["info"], ""))

    assert syncer.start(folder, DownloadConfig())
    status = _wait(syncer, folder)
    assert status.error == "" and status.summary.added == 1
    assert set(store.read(folder, lambda pl: list(pl.items))) == {"youtube a", "youtube b"}

    listing["info"] = _info(["z"], pid="PL2")
    syncer.start(folder, DownloadConfig())
    assert _wait(syncer, folder).error == ERROR_OTHER_PLAYLIST
    assert "youtube z" not in store.read(folder, lambda pl: list(pl.items))
