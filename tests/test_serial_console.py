import base64
import pathlib
import subprocess
import tempfile
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'scripts'))
from serial_console import ConsoleHandshake, guest_command, guest_readiness


class SerialConsoleTests(unittest.TestCase):
    def setUp(self):
        self.command = b'run guest checks\n'
        self.console = ConsoleHandshake(self.command)

    def test_activation_sends_only_enter_not_the_checks(self):
        actions = self.console.feed(b'Please press Enter to activate this console.\r\n')
        self.assertEqual(actions, [b'\n'])
        self.assertFalse(self.console.command_sent)

    def test_login_banner_does_not_trigger_early_commands(self):
        self.console.feed(b'Please press Enter to activate this console.\r\n')
        self.assertEqual(self.console.feed(b"login[1017]: root login on 'ttyS0'\r\nBusyBox shell\r\n"), [])
        self.assertFalse(self.console.command_sent)
        self.assertEqual(self.console.feed(b'root@(none):~# '), [self.command])

    def test_split_prompt_is_recognized_and_command_sent_once(self):
        self.console.feed(b'Please press Enter')
        self.assertEqual(self.console.feed(b'\r\nroot@OpenWrt-PVE:'), [])
        self.assertEqual(self.console.feed(b'~# '), [self.command])
        self.assertEqual(self.console.feed(b'root@OpenWrt-PVE:~# '), [])

    def test_already_active_shell_is_supported(self):
        self.assertEqual(self.console.feed(b'root@OpenWrt-PVE:/# '), [self.command])

    def test_echoed_printf_is_not_a_success_marker(self):
        self.console.feed(b'root@OpenWrt:~# ')
        self.console.feed(b"printf '\\nSMOKE_%s=%s\\n' RESULT \"$r\"\r\n")
        self.assertIsNone(self.console.result)

    def test_long_checks_are_transported_in_short_tty_lines(self):
        script = 'printf "' + ('x' * 5000) + '"\n'
        command = guest_command(script).decode()
        lines = command.splitlines()
        self.assertLess(max(map(len, lines)), 100)
        encoded = ''.join(lines[2:-2])
        self.assertEqual(base64.b64decode(encoded).decode(), script)


    def test_readiness_accepts_an_up_interface_without_literal_quote_characters(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = pathlib.Path(directory) / 'defaults applied'
            marker.touch()
            stubs = "ubus() { printf '{}'; }; jsonfilter() { cat >/dev/null; [ \"$2\" = '@.up' ] || return 2; printf true; }; "
            result = subprocess.run(['bash', '-c', stubs + guest_readiness(str(marker))])
            self.assertEqual(result.returncode, 0)

    def test_readiness_rejects_a_down_interface(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = pathlib.Path(directory) / 'defaults-applied'
            marker.touch()
            stubs = "ubus() { printf '{}'; }; jsonfilter() { cat >/dev/null; printf false; }; "
            result = subprocess.run(['bash', '-c', stubs + guest_readiness(str(marker))])
            self.assertNotEqual(result.returncode, 0)

    def test_readiness_requires_completed_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = pathlib.Path(directory) / 'missing'
            result = subprocess.run(['bash', '-c', guest_readiness(str(marker))])
            self.assertNotEqual(result.returncode, 0)

    def test_guest_success_is_recorded(self):
        self.console.feed(b'root@OpenWrt:~# ')
        self.console.feed(b'\r\nSMOKE_RESULT=0\r\n')
        self.assertEqual(self.console.result, 0)

    def test_guest_failure_is_not_treated_as_success(self):
        self.console.feed(b'root@OpenWrt:~# ')
        self.console.feed(b'\r\nSMOKE_RESULT=1\r\n')
        self.assertEqual(self.console.result, 1)


if __name__ == '__main__':
    unittest.main()
