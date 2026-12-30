"""python3 -m unittest tests/test_script.py: the parts that need no Checkmk."""
import http.server
import importlib.machinery
import importlib.util
import json
import os
import pathlib
import socket
import tempfile
import threading
import time
import unittest

path = str(pathlib.Path(__file__).parent.parent / "notifications" / "automatio")
loader = importlib.machinery.SourceFileLoader("automatio_notification", path)
script = importlib.util.module_from_spec(importlib.util.spec_from_loader("automatio_notification", loader))
loader.exec_module(script)

SERVICE = {"WHAT": "SERVICE", "HOSTNAME": "web-1", "SERVICEDESC": "Disk /var", "SERVICESTATE": "CRITICAL", "SERVICEOUTPUT": "97% used", "LONGSERVICEOUTPUT": "a\\nb"}


class Service:
    """Stands in for Automatio."""

    def __init__(self, *answers):
        calls = self.calls = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                calls.append((self.command, self.path, json.loads(body or b"null"), self.headers["Authorization"]))
                status, answer = answers[min(len(calls), len(answers)) - 1]
                data = answer if isinstance(answer, bytes) else json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_POST = do_GET

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.api = script.Automatio(" key ", base_url=f"http://127.0.0.1:{self.server.server_port}", pause=0)


class Calls(unittest.TestCase):
    def test_a_start_is_repeated_with_the_same_key(self):
        service = Service((502, b"<html>"), (202, {"jobId": "t"}))
        self.assertEqual(service.api.start("Look", "k1"), "t")
        self.assertEqual(service.calls, [("POST", "/agent", {"goal": "Look", "idempotencyKey": "k1"}, "Bearer key")] * 2)

    def test_a_refusal_says_why(self):
        for answer, words in (((401, {}), "The API key is wrong"), ((402, {"error": "No credits left."}), "No credits left."), ((500, b""), "(500)"), ((200, b"[]"), "(200)")):
            with self.assertRaises(script.AutomatioError) as caught:
                Service(answer).api.get("t")
            self.assertIn(words, str(caught.exception))
        with self.assertRaises(script.AutomatioError) as caught:
            script.Automatio("key", base_url="http://127.0.0.1:1", pause=0).get("t")
        self.assertIn("Could not reach Automatio", str(caught.exception))


class Texts(unittest.TestCase):
    def test_the_task(self):
        self.assertEqual(script.fill_in("$HOSTNAME$: $PROBLEM$ $NOTHING$ $5", SERVICE),
                         "web-1: Host: web-1\nService: Disk /var\nState: CRITICAL\nOutput: 97% used\nDetails: a\nb $NOTHING$ $5")
        self.assertEqual(script.fill_in("$PROBLEM$", {"WHAT": "HOST", "HOSTNAME": "web-1", "HOSTSTATE": "DOWN", "HOSTOUTPUT": "No answer"}), "Host: web-1\nState: DOWN\nOutput: No answer")

    def test_the_comment(self):
        say = lambda **task: script.comment({"jobId": "t", "status": "completed", **task})  # noqa: E731
        self.assertEqual(say(result="1. Look\n\n2. Clean; up\n"), "1. Look | 2. Clean; up https://automatio.ai/chat/t")
        self.assertIn("without an answer", say(result=None))
        self.assertIn("may not be complete", say(result="x", stoppedEarly="budget"))
        self.assertIn("in Automatio only", say(result="x", resultWithheld=True))
        self.assertIn("has a question", say(status="awaiting_input"))
        self.assertIn("ended as failed", say(status="failed"))
        long = say(result="ü" * 9000)
        self.assertEqual(len(long), 2000)
        self.assertTrue(long.endswith(" [...] https://automatio.ai/chat/t"))


class OnTheSite(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.environ["OMD_ROOT"] = self.root
        os.makedirs(f"{self.root}/tmp/run")
        self.live = socket.socket(socket.AF_UNIX)
        self.live.bind(f"{self.root}/tmp/run/live")
        self.live.listen()
        self.addCleanup(self.live.close)

    def heard(self):
        connection, _ = self.live.accept()
        with connection:
            return connection.makefile().read()

    def test_the_answer_becomes_a_comment(self):
        service = Service((200, {"status": "running"}), (503, b""), (200, {"status": "completed", "result": "Line 1\nLine 2"}))
        script.wait(service.api, SERVICE, "t", 1, 0.01)
        self.assertRegex(self.heard(), r"^COMMAND \[\d+\] ADD_SVC_COMMENT;web-1;Disk /var;1;Automatio;Line 1 \| Line 2 https://automatio.ai/chat/t\n\n$")
        script.wait(service.api, {"WHAT": "HOST", "HOSTNAME": "web-1"}, "t", 0, 0.01)
        self.assertRegex(self.heard(), r"ADD_HOST_COMMENT;web-1;1;Automatio;No answer after 0 minutes. The task: https://automatio.ai/chat/t")

    def test_the_same_problem_counts_once(self):
        folder = f"{self.root}/var/automatio"
        self.assertEqual([script.first_time(folder, "a"), script.first_time(folder, "a"), script.first_time(folder, "b")], [True, False, True])
        os.utime(f"{folder}/a", (time.time() - 40 * 86400,) * 2)
        self.assertTrue(script.first_time(folder, "a"))


if __name__ == "__main__":
    unittest.main()
