"""Installs the package in a fresh Checkmk site and lets a problem start a task. Automatio is a stand-in.

python3 tests/in_checkmk.py <image>
"""
import base64
import http.server
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ANSWER = "1. Run du -sh /var/log/* to see what is large.\n2. Clear old journals: journalctl --vacuum-time=7d\n3. Check that logrotate runs every day."
seen = []
key = {"right": "test-key"}


class Automatio(http.server.BaseHTTPRequestHandler):
    def handle_call(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        seen.append((self.command, body))
        if self.headers["Authorization"] != f"Bearer {key['right']}":
            answer = 401, {}
        elif self.command == "POST":
            answer = 202, {"jobId": f"example-{len(seen)}", "status": "running"}
        else:
            answer = 200, {"status": "completed", "result": ANSWER, "creditsSpent": 21} if len(seen) > 3 else {"status": "running"}
        data = json.dumps(answer[1]).encode()
        self.send_response(answer[0])
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_call

    def log_message(self, *args):
        pass


def site(command, text=None):
    done = subprocess.run(["docker", "exec", "-i", "checkmk", "su", "-", "cmk", "-c", command], input=text, capture_output=True, text=True, check=False)
    if done.returncode:
        raise SystemExit(f"{command}: {done.stdout}{done.stderr}")
    return done.stdout


def rest(method, path, body=None):
    request = urllib.request.Request(
        f"http://localhost:8080/cmk/check_mk/api/1.0{path}", None if body is None else json.dumps(body).encode(), method=method,
        headers={"Authorization": "Basic " + base64.b64encode(b"cmkadmin:test-pass-1").decode(), "Content-Type": "application/json", "Accept": "application/json", "If-Match": "*"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{method} {path}: {error.code} {error.read().decode()[:3000]}") from error


def until(what, look, seconds=300):
    end = time.time() + seconds
    while time.time() < end:
        try:
            found = look()
        except SystemExit as error:  # the core is restarting
            print("   ", str(error).strip(), flush=True)
            found = None
        if found:
            print("ok", what, flush=True)
            return found
        time.sleep(3)
    print("calls:", seen)
    print(site("touch var/log/notify.log; tail -n 60 var/log/notify.log; cat var/log/automatio.log 2>/dev/null; echo 'GET services\nColumns: host_name description state' | lq"))
    raise SystemExit(f"FAILED: {what}")


threading.Thread(target=http.server.ThreadingHTTPServer(("0.0.0.0", 9900), Automatio).serve_forever, daemon=True).start()
subprocess.run(["docker", "run", "-d", "--name", "checkmk", "-p", "8080:5000", "--add-host", "host.docker.internal:host-gateway",
                "-e", "CMK_PASSWORD=test-pass-1", sys.argv[1]], check=True, stdout=subprocess.DEVNULL)
until("the site runs", lambda: subprocess.run(["docker", "exec", "checkmk", "su", "-", "cmk", "-c", "omd status"], capture_output=True, check=False).returncode == 0)

subprocess.run(["docker", "cp", "automatio-1.0.1.mkp", "checkmk:/tmp/automatio-1.0.1.mkp"], check=True)
print(site("mkp add /tmp/automatio-1.0.1.mkp && mkp enable automatio 1.0.1 && mkp list"))
site("cat >> etc/environment", "\nAUTOMATIO_BASE_URL=http://host.docker.internal:9900\nAUTOMATIO_LOOK_SECONDS=1\n")
site("omd restart")

rest("POST", "/domain-types/host_config/collections/all", {"folder": "/", "host_name": "web-1", "attributes": {"ipaddress": "127.0.0.1", "tag_agent": "no-agent"}})
site("cat > local/lib/nagios/plugins/check_test_disk && chmod 755 local/lib/nagios/plugins/check_test_disk",
     "#!/bin/sh\nif [ -e /tmp/full ]; then echo '97% used, 1.2 GB free'; exit 2; fi\necho '41% used'\n")
rest("POST", "/domain-types/rule/collections/all", {
    "ruleset": "custom_checks", "folder": "/", "properties": {}, "conditions": {},
    "value_raw": repr({"service_description": "Disk /var", "command_line": "check_test_disk"})})
form = {"api_key": ["explicit_password", "", "old-key", False], "wait_minutes": 5}
made = rest("POST", "/domain-types/configuration_entity/collections/all", {
    "entity_type": "notification_parameter", "entity_type_specifier": "automatio",
    "data": {"general": {"description": "Automatio", "comment": "", "docu_url": ""}, "parameter_properties": {"method_parameters": form}}})
print("the form took the values:", made["id"])
site("cat >> etc/check_mk/conf.d/wato/notifications.mk", f"""
notification_rules += [{{'rule_id': 'c0c0c0c0-0000-4000-8000-000000000001', 'description': 'Hand over to Automatio', 'comment': '', 'docu_url': '', 'disabled': False, 'allow_disable': True,
  'contact_object': False, 'contact_all': False, 'contact_all_with_email': False, 'contact_users': ['cmkadmin'], 'notify_plugin': ('automatio', {made['id']!r})}}]
""")
rest("POST", "/domain-types/activation_run/actions/activate-changes/invoke", {"redirect": False, "sites": [], "force_foreign_changes": True})


def rows(query):
    return json.loads(site("lq", query + "\nOutputFormat: json\n") or "[]")


def check(before):
    site(f"{before}; lq", f"COMMAND [{int(time.time())}] SCHEDULE_FORCED_SVC_CHECK;web-1;Disk /var;{int(time.time())}\n")


until("the service is there and fine", lambda: rows("GET services\nColumns: state has_been_checked\nFilter: description = Disk /var") == [[0, 1]])
check("touch /tmp/full")
until("a wrong key is told", lambda: "The API key is wrong" in site("touch var/log/notify.log; tail -n 200 var/log/notify.log"))

key["right"] = "old-key"
check("rm /tmp/full")
until("the service is fine again", lambda: rows("GET services\nColumns: state\nFilter: description = Disk /var") == [[0]])
time.sleep(5)
assert len([1 for method, _ in seen if method == "POST"]) == 1, "a recovery starts nothing"
check("touch /tmp/full")
comments = until("the answer is a comment", lambda: rows("GET comments\nColumns: service_description author comment\nFilter: author = Automatio"))
print(comments)
assert comments[0][:2] == ["Disk /var", "Automatio"] and ANSWER.replace("\n", " | ") in comments[0][2]
goal = [body["goal"] for method, body in seen if method == "POST"][-1]
print(goal)
for part in ("Host: web-1", "Service: Disk /var", "State: CRITICAL", "Output: 97% used, 1.2 GB free"):
    assert part in goal, part

calls = len(seen)
site("lq", f"COMMAND [{int(time.time())}] SEND_CUSTOM_SVC_NOTIFICATION;web-1;Disk /var;0;cmkadmin;Please look again\n")
until("a person can ask again", lambda: len(rows("GET comments\nColumns: comment\nFilter: author = Automatio")) == 2)
assert len([1 for method, _ in seen[calls:] if method == "POST"]) == 1
print(site("grep -i automatio var/log/notify.log | tail -n 12; cat var/log/automatio.log 2>/dev/null || true"))
print("all steps passed")
