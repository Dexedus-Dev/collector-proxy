import json
from mitmproxy import http
from datetime import datetime


class DiscordVoiceInterceptor:
    def __init__(self):
        self.ws_server = None
        self.user_id = None
        self.server_id = None
        self.session_id = None
        self.token = None
        self.base_data = None
        self.found_all = False
        self.Final = False

    def request(self, flow: http.HTTPFlow):
        if "discord" not in flow.request.pretty_host:
            return

        auth = flow.request.headers.get("Authorization")
        if auth and not self.base_data:
            self.base_data = auth

    def response(self, flow: http.HTTPFlow):
        if "discord" not in flow.request.pretty_host:
            return
        if not flow.response.content:
            return

        try:
            data = json.loads(flow.response.content)
            self.ws_server = self.ws_server or data.get("endpoint")
            self.session_id = self.session_id or data.get("session_id")
            self.user_id = self.user_id or data.get("user_id")

            token = data.get("token")
            self.token = token

            self.check_complete()
        except Exception:
            pass

    def websocket_message(self, flow: http.HTTPFlow):
        try:
            msg = flow.websocket.messages[-1].content
            if isinstance(msg, bytes):
                msg = msg.decode(errors="ignore")

            payload = json.loads(msg)
            d = payload.get("d")

            if not isinstance(d, dict):
                return

            # VOICE_STATE_UPDATE / VOICE_SERVER_UPDATE
            if "server_id" in d:
                self.server_id = self.server_id or d["server_id"]

            if "session_id" in d:
                self.session_id = self.session_id or d["session_id"]

            if "user_id" in d:
                self.user_id = self.user_id or d["user_id"]

            if "token" in d:
                self.token = self.token or d["token"]

            if "endpoint" in d:
                ep = d["endpoint"]
                if not ep.startswith("wss://"):
                    ep = "wss://" + ep
                self.ws_server = self.ws_server or ep

            self.check_complete()
        except Exception:
            pass

    def check_complete(self):
        all_set = all([
            self.ws_server,
            self.server_id,
            self.user_id,
            self.session_id,
            self.token
        ])

        if all_set and not self.found_all:
            self.found_all = True
            self.Final = True
            self.save()

    def websocket_start(self, flow):
        url = flow.request.url

        if "discord.media" not in flow.request.pretty_host:
            return

        if flow.request.scheme == "https":
            ws_url = "wss://" + url[len("https://"):]
        elif flow.request.scheme == "http":
            ws_url = "ws://" + url[len("http://"):]
        else:
            return

        self.ws_server = self.ws_server or ws_url
        self.check_complete()

    def save(self):
        all_set = all([
            self.ws_server,
            self.server_id,
            self.user_id,
            self.session_id,
            self.token,
            self.base_data
        ])

        if all_set:
            self.found_all = True

        data = {
            "ws_server": self.ws_server,
            "user_id": self.user_id,
            "server_id": self.server_id,
            "session_id": self.session_id,
            "auth_token": self.base_data,
            "token": self.token,
            "timestamp": datetime.now().isoformat()
        }
        with open("data.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

interceptor = DiscordVoiceInterceptor()
addons = [interceptor]