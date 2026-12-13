"""Behavioral checks for the official detail-page update fallback."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import auto_update as updater


DETAIL_PAGE = """
<div class="chitietketqua_title">
  <h5>Kỳ quay thưởng <b>#01033</b> ngày <b>27/11/2026</b></h5>
</div>
<div class="day_so_ket_qua_v2">
  <span class="bong_tron small">03</span>
  <span class="bong_tron small">12</span>
  <span class="bong_tron small">18</span>
  <span class="bong_tron small">28</span>
  <span class="bong_tron small">33</span>
  <span class="bong_tron small no-margin-right active">07</span>
</div>
"""


class DetailPageParsingTests(unittest.TestCase):
    def test_parses_a_matching_official_draw(self):
        self.assertEqual(
            updater.parse_detail_draw_page(DETAIL_PAGE, 1033),
            {
                "draw_id": 1033,
                "draw_code": "01033",
                "date": "27/11/2026",
                "num1": 3,
                "num2": 12,
                "num3": 18,
                "num4": 28,
                "num5": 33,
                "special": 7,
                "numbers_str": "03 12 18 28 33 | 07",
            },
        )

    def test_treats_explicitly_missing_draw_as_end_of_results(self):
        self.assertIsNone(
            updater.parse_detail_draw_page("<body>Không tìm thấy kết quả [01034]</body>", 1034)
        )

    def test_rejects_a_page_for_the_wrong_draw(self):
        with self.assertRaisesRegex(ValueError, "expected #01032"):
            updater.parse_detail_draw_page(DETAIL_PAGE, 1032)



class GitHubActionErrorTests(unittest.TestCase):
    def test_emits_an_escaped_github_error_annotation(self):
        output = io.StringIO()
        with patch.dict(updater.os.environ, {"GITHUB_ACTIONS": "true"}):
            with redirect_stdout(output):
                updater.report_github_action_error("listing 403%\r\nfallback")

        self.assertEqual(
            output.getvalue(),
            "::error title=Official results unavailable::listing 403%25%0D%0Afallback\n",
        )

    def test_is_silent_outside_github_actions(self):
        output = io.StringIO()
        with patch.dict(updater.os.environ, {"GITHUB_ACTIONS": "false"}):
            with redirect_stdout(output):
                updater.report_github_action_error("source unavailable")

        self.assertEqual(output.getvalue(), "")


XOSOMINHNGOC_HTML = """
<article>
  <header class="vk-dai">
    <div class="vk-ten"><p>Mở thưởng 21 giờ, Chủ nhật ngày 13/12/2026</p></div>
    <a class="vk-kyve"><small>Kỳ vé</small><b>#01066</b></a>
  </header>
  <div class="vk-so">
    <ul class="vk-bong"><li>09</li><li>15</li><li>18</li><li>20</li><li>21</li><li class="db">12</li></ul>
  </div>
</article>
<a class="vlitem" href="/kqxs-lotto-535-ngay-13-12-2026">
  <span class="vlky"><b>#01065</b><time>CN 13/12/2026 <small>(13h)</small></time></span>
  <span class="vlso"><span class="kq">01</span><span class="kq">02</span><span class="kq">21</span><span class="kq">33</span><span class="kq">35</span><span class="kq db">11</span></span>
</a>
"""

KETQUADIENTOAN_HTML = """
<div class="box_kqxsdt box_kqxs_lotto">
  <div class="title_tt">Kỳ vé #01066 | Chủ nhật, 13/12/2026 - 21H</div>
  <div class="box_ketqua">
    <span class="ball ball_lotto">09</span>
    <span class="ball ball_lotto">15</span>
    <span class="ball ball_lotto">18</span>
    <span class="ball ball_lotto">20</span>
    <span class="ball ball_lotto">21</span>
    <span class="ball ball_power2 ball_lotto">12</span>
  </div>
</div>
"""

XSMN_HTML = """
<li id="load_kq_lotto535_0">
  <div class="lotto535-banner">Kỳ vé <b>#01066</b> | <b>13/12/2026</b> - Lúc 21:00</div>
  <div class="lotto535-balls-row">
    <span class="lotto535-ball">09</span>
    <span class="lotto535-ball">15</span>
    <span class="lotto535-ball">18</span>
    <span class="lotto535-ball">20</span>
    <span class="lotto535-ball">21</span>
    <span class="lotto535-ball lotto535-ball--special">12</span>
  </div>
</li>
"""


class BackupSourceParsingTests(unittest.TestCase):
    def test_parses_xosominhngoc_article_and_list(self):
        rows = updater.parse_xosominhngoc_draws(XOSOMINHNGOC_HTML)
        self.assertEqual([r["draw_id"] for r in rows], [1066, 1065])
        self.assertEqual(rows[0]["numbers_str"], "09 15 18 20 21 | 12")
        self.assertEqual(rows[1]["numbers_str"], "01 02 21 33 35 | 11")

    def test_parses_ketquadientoan_and_xsmn(self):
        kqd = updater.parse_ketquadientoan_draws(KETQUADIENTOAN_HTML)
        xsmn = updater.parse_xsmn_draws(XSMN_HTML)
        self.assertEqual(len(kqd), 1)
        self.assertEqual(kqd[0], xsmn[0])
        self.assertEqual(kqd[0]["draw_id"], 1066)
        self.assertEqual(kqd[0]["date"], "13/12/2026")

    def test_select_contiguous_rejects_gaps(self):
        rows = updater.parse_xosominhngoc_draws(XOSOMINHNGOC_HTML)
        self.assertEqual([r["draw_id"] for r in updater.select_contiguous_new_draws(rows, 1064, "test")], [1065, 1066])
        self.assertEqual(updater.select_contiguous_new_draws(rows, 1066, "test"), [])
        with self.assertRaisesRegex(ValueError, "thiếu các kỳ trung gian"):
            updater.select_contiguous_new_draws(rows, 1063, "test")

    def test_backup_chain_falls_back_to_second_source(self):
        with patch.object(updater, "_fetch_html", side_effect=[RuntimeError("down"), KETQUADIENTOAN_HTML]):
            new_draws = updater.fetch_new_draws_from_backup_sources(1065)
        self.assertEqual([d["draw_id"] for d in new_draws], [1066])

    def test_backup_chain_checks_next_source_when_first_is_stale(self):
        stale_xsmn_source = """
        <a class="vlitem" href="/kqxs-lotto-535-ngay-13-12-2026">
          <span class="vlky"><b>#01065</b><time>CN 13/12/2026 <small>(13h)</small></time></span>
          <span class="vlso"><span class="kq">01</span><span class="kq">02</span><span class="kq">21</span><span class="kq">33</span><span class="kq">35</span><span class="kq db">11</span></span>
        </a>
        """
        with patch.object(updater, "_fetch_html", side_effect=[stale_xsmn_source, KETQUADIENTOAN_HTML]):
            new_draws = updater.fetch_new_draws_from_backup_sources(1065)
        self.assertEqual([d["draw_id"] for d in new_draws], [1066])

    def test_backup_chain_returns_empty_when_all_sources_are_current(self):
        with patch.object(
            updater,
            "_fetch_html",
            side_effect=[XOSOMINHNGOC_HTML, KETQUADIENTOAN_HTML, XSMN_HTML],
        ):
            new_draws = updater.fetch_new_draws_from_backup_sources(1066)
        self.assertEqual(new_draws, [])


if __name__ == "__main__":
    unittest.main()
