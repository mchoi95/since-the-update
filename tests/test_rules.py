"""Small checks for the mistakes I've already made once. Run: python -m unittest discover -s tests"""
import json
import os
import unittest

from stu import facts as F
from stu.diff import COULD, UNSURE, compare, level
from stu.fetch import NotOfficial, guard


def scan(files, own=(), platform=None):
    s = F.Scan(own, platform)
    for path, blob in files.items():
        s.file(path, blob)
    return {"capabilities": s.caps, "hosts": {k: v for k, v in s.hosts.items() if v["kind"] != "ignored"}, "hidden": s.hidden}


NOTHING = scan({})


class FalseAlarms(unittest.TestCase):
    def test_form_checker_is_not_reading_the_computer_name(self):
        self.assertNotIn("device-name", scan({"a.js": b"z.hostname()"})["capabilities"])
        self.assertIn("device-name", scan({"a.js": b"const os=require('os');os.hostname()"})["capabilities"])

    def test_link_in_a_comment_is_not_a_destination(self):
        self.assertEqual(scan({"a.js": b"// see https://random-blog.net/post\nlet a=1"})["hosts"], {})
        self.assertIn("random-blog.net", scan({"a.js": b'fetch("https://random-blog.net/post")'})["hosts"])

    def test_brand_name_is_not_an_advertising_service(self):
        self.assertEqual(scan({"a.js": b'let brands=["https://appsflyer.com","https://braze.com"]'})["hosts"]["appsflyer.com"]["kind"], "unknown")

    def test_renamed_build_file_is_the_same_file(self):
        self.assertEqual(F.steady_name("x/chunk-BxTuI-fC.js"), F.steady_name("x/chunk-Qz81kLmN.js"))
        self.assertNotEqual(F.steady_name("x/frame-shell-call.js"), F.steady_name("x/frame-shell-broker.js"))

    def test_foreign_letters_are_still_text(self):
        for pad in range(4):
            self.assertTrue(F.looks_text(b"x" * pad + "設定を開く".encode() * 9000))


    def test_one_stray_character_does_not_make_a_script_scrambled(self):
        self.assertEqual(scan({"a.js": b"let key=`${a}\0${b}`;" + b"let next=1;" * 200})["hidden"], {})
        self.assertEqual([h["kind"] for h in scan({"a.js": os.urandom(3000)})["hidden"].values()], ["scrambled-script"])

    def test_list_of_allowed_sites_is_not_contact(self):
        self.assertEqual(scan({"allow.json": b'["https://script.hotjar.com"]'})["hosts"]["script.hotjar.com"]["kind"], "unknown")
        self.assertEqual(scan({"a.js": b'load("https://script.hotjar.com")'})["hosts"]["script.hotjar.com"]["kind"], "replay")

    def test_renamed_browser_engine_is_still_the_engine(self):
        blob = b"\xcf\xfa\xed\xfe" + b"\0" * 41_000_000 + b"Chrome/159.0.1.2 blink:: chrome://gpu https://doubleclick.net"
        self.assertEqual(scan({"Any Name.framework/Any Name": blob})["hosts"], {})

    def test_mac_command_in_a_windows_app_is_ignored(self):
        js = {"a.js": b'run("system_profiler SPHardwareDataType")'}
        self.assertNotIn("device-id", scan(js, platform="win")["capabilities"])
        self.assertIn("device-id", scan(js, platform="mac")["capabilities"])


class Honesty(unittest.TestCase):
    def test_only_two_labels(self):
        new = scan({"a.js": b"require('os');os.hostname();desktopCapturer.getSources();x='https://api.segment.io';y='https://zzz.net'",
                    "b.bin": os.urandom(5000)})
        found = compare(NOTHING, new, "mac", ["chat"]) + compare(new, NOTHING, "mac", ["chat"])
        self.assertEqual({f["label"] for f in found}, {COULD, UNSURE})
        self.assertGreater(len(found), 6)

    def test_no_sentence_claims_the_app_did_something(self):
        for c in F.CAPS:
            self.assertTrue(c["could"].startswith("It could"), c["id"])
        for k in F.HOSTS["kinds"].values():
            self.assertTrue(k["could"].startswith("It could"))

    def test_every_company_gets_the_same_result(self):
        """No company is named in the rules, and the kinds of app are the only thing that changes the wording."""
        with open(os.path.join(F.HERE, "apps.json"), encoding="utf-8") as f:
            apps = json.load(f)["apps"]
        for name in ("capabilities.json", "hosts.json"):
            with open(os.path.join(F.HERE, "rules", name), encoding="utf-8") as f:
                rules = f.read()
            for a in apps:
                for word in (a["name"], a["maker"]):
                    self.assertNotIn(word, rules)

    def test_same_version_says_nothing(self):
        s = scan({"a.js": b"desktopCapturer.getSources()"})
        self.assertEqual(compare(s, s, "mac", []), [])
        self.assertEqual(level([]), "quiet")


class Steady(unittest.TestCase):
    def test_evidence_is_the_same_whatever_order_it_was_found_in(self):
        import random
        many = [{"how": "calls", "what": f"Part{i}", "where": "app"} for i in range(40)] + [{"how": "declared", "what": "zz", "where": "app"}]
        want = F.strongest(many)
        self.assertEqual(len(want), 12)
        self.assertIn("zz", [e["what"] for e in want])  # what the app openly lists is never crowded out
        for _ in range(20):
            random.shuffle(many)
            self.assertEqual(F.strongest(many), want)


class Official(unittest.TestCase):
    def test_other_hosts_are_refused(self):
        guard("https://slack.com/x", ["slack.com"])
        for bad in ("http://slack.com/x", "https://slack.com.evil.example/x", "https://mirror.example/x"):
            with self.assertRaises(NotOfficial):
                guard(bad, ["slack.com"])


class Hostile(unittest.TestCase):
    def test_broken_programs_do_not_crash_it(self):
        for start in (b"MZ", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe\0\0\0\2"):
            for n in (4, 70, 400, 5000):
                scan({"x.exe": start + os.urandom(n)})


if __name__ == "__main__":
    unittest.main()
