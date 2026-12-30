import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from nexus.app import create_app
from nexus.config import Settings

class ControlTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.settings=Settings(data=self.home)
        self.start()
        self.url="/api/conversations/"+str(self.c.post("/api/conversations",json={}).json()["id"])+"/chat"

    def start(self):
        app=create_app(self.settings)
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"x-nexus-token":app.state.token})
        self.addCleanup(self.c.close)

    def chat(self,text,approval=""):
        return self.c.post(self.url,json=dict(message=text,provider="offline",approval=approval,confirm_action=bool(approval)))

    def preview(self,*steps):
        return self.c.post("/api/control/preview",json={"steps":list(steps)})

    def run_plan(self,approval,confirm=True):
        return self.c.post("/api/control/run",json=dict(approval=approval,confirm=confirm))

    def permit(self,**values):
        self.c.put("/api/preferences",json=values)

    def test_daily(self):
        command="Run daily check"
        r=self.chat(command).json()
        self.assertIn("battery",r["confirm"])
        self.assertIn("CPU",self.chat(command,r["approval"]).json()["answer"])
        self.assertEqual(self.chat(command,r["approval"]).status_code,409)

    def test_chat_approval(self):
        self.permit(launch=True)
        text="Open Notepad and Calculator"
        with patch("nexus.tools.launch_app",return_value="OK") as call:
            preview=self.chat(text).json()
            call.assert_not_called()
            self.assertEqual(self.chat("Run study mode",preview["approval"]).status_code,409)
            call.assert_not_called()
            self.chat(text,self.chat(text).json()["approval"])
            self.assertEqual([r.args[0] for r in call.call_args_list],["notepad","calculator"])

    def test_revocation(self):
        self.permit(launch=True)
        token=self.preview("5 minute focus","notepad").json()["approval"]
        self.permit(launch=False)
        self.assertEqual(self.run_plan(token).status_code,403)
        self.assertFalse(self.c.get("/api/tasks").json())

    def test_cancel_and_expire(self):
        token=self.preview("25 minute focus").json()["approval"]
        self.assertEqual(self.run_plan(token,False).status_code,403)
        with patch("nexus.automation.time.monotonic",return_value=10**14):
            self.assertEqual(self.run_plan(token).status_code,409)
        self.assertFalse(self.c.get("/api/tasks").json())

    def test_stop_on_failure(self):
        self.permit(launch=True)
        with patch("nexus.tools.launch_app",side_effect=OSError):
            token=self.preview("paint","5 minute focus").json()["approval"]
            self.assertIn("Stopped at paint",self.run_plan(token).text)
            self.assertFalse(self.c.get("/api/tasks").json())
            self.assertIn("workflow.paint",self.c.get("/api/audit").text)

    def test_saved(self):
        form={"name":"Reading time","steps":["15 minute focus"]}
        self.assertEqual(self.c.post("/api/control/save",json=form).status_code,201)
        self.assertEqual(self.c.post("/api/control/save",json=form).status_code,409)
        self.start()
        self.assertIn("Reading time",self.chat("/workflows").text)
        cmd="Run reading time"
        self.chat(cmd,self.chat(cmd).json()["approval"])
        self.assertEqual(len(self.c.get("/api/tasks").json()),1)
        self.c.delete("/api/control/saved/1")
        self.assertNotIn("Reading time",self.chat("/workflows").text)

    def test_shortcuts(self):
        self.assertEqual(self.preview("sound settings").status_code,403)
        self.permit(shortcuts=True)
        self.assertEqual(self.preview("downloads").status_code,403)
        self.assertIn("sound settings",self.chat("Open sound settings").json()["confirm"])
        self.permit(shortcuts=True,folders=["Downloads"])
        with patch("nexus.automation.Path.home",return_value=self.home):
            self.assertEqual(self.preview("downloads").status_code,409)
            (self.home/"Downloads").mkdir()
            self.assertIn("approval",self.preview("downloads").json())

    def test_limits(self):
        for steps in [[],["notepad","notepad"],["5 minute focus","15 minute focus"],["other.exe"],["../Desktop"]]:
            self.assertEqual(self.preview(*steps).status_code,422)
        self.assertEqual(self.c.get("/api/control",headers={"x-nexus-token":""}).status_code,403)
        self.assertIn("No steps ran",self.chat("Open Calculator and fake").text)

    def test_channel_binding(self):
        token=self.preview("5 minute focus").json()["approval"]
        self.assertEqual(self.chat("Start 5 minute focus",token).status_code,409)
        self.assertFalse(self.c.get("/api/tasks").json())
