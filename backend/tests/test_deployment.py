import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase


class DeploymentSettingsTests(TestCase):
    def run_settings_check(self, script, **settings):
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("DJANGO_", "STATIC_", "MEDIA_"))
        }
        env.update({
            "DJANGO_SECRET_KEY": "test-key",
            "DJANGO_DEBUG": "false",
            "DJANGO_ALLOWED_HOSTS": "testserver",
            "USE_SQLITE": "true",
            **settings,
        })
        return subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parent.parent,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )

    def test_cookie_security_is_opted_out_explicitly(self):
        script = (
            "from config.settings import SESSION_COOKIE_SECURE, CSRF_COOKIE_SECURE; "
            "print(SESSION_COOKIE_SECURE, CSRF_COOKIE_SECURE)"
        )
        self.assertEqual(self.run_settings_check(script).stdout.strip(), "True True")
        self.assertEqual(
            self.run_settings_check(script, DJANGO_SECURE_COOKIES="false").stdout.strip(),
            "False False",
        )

    def test_collected_static_is_served_with_debug_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "app2-test.css").write_text("body{}", encoding="utf-8")
            script = """
import django
from django.test import Client
django.setup()
response = Client().get('/static/app2-test.css')
assert response.status_code == 200
assert b''.join(response.streaming_content) == b'body{}'
"""
            self.run_settings_check(
                script,
                DJANGO_SETTINGS_MODULE="config.settings",
                STATIC_ROOT=directory,
            )

    def test_unreadable_env_is_allowed_when_systemd_supplies_secret(self):
        script = """
from unittest.mock import patch
with patch('pathlib.Path.is_file', return_value=True), patch('os.access', return_value=False):
    from config.settings import SECRET_KEY
assert SECRET_KEY == 'test-key'
"""
        self.run_settings_check(script)
