"""Wait for an actual shell before writing QEMU guest commands."""
import base64
import re
import textwrap


class ConsoleHandshake:
    def __init__(self, command):
        self.command = command
        self.activated = False
        self.command_sent = False
        self.result = None
        self._output = bytearray()

    def feed(self, data):
        self._output.extend(data)
        if self.command_sent:
            match = re.search(rb'SMOKE_RESULT=(\d+)', self._output)
            if match:
                self.result = int(match.group(1))
            return []
        if re.search(rb'root@[^\r\n]*# ', self._output):
            self.command_sent = True
            return [self.command]
        if not self.activated and b'Please press Enter' in self._output:
            self.activated = True
            return [b'\n']
        return []


def guest_command(script):
    """Keep every interactive TTY line short; run the full checks from a file."""
    encoded = base64.b64encode(script.encode()).decode()
    lines = '\n'.join(textwrap.wrap(encoded, 64))
    return ("\nbase64 -d > /tmp/openwrt-smoke-check.sh <<'OWRT_SMOKE_END'\n" +
            lines + "\nOWRT_SMOKE_END\n/bin/sh /tmp/openwrt-smoke-check.sh\n").encode()


def guest_readiness(marker='/etc/openwrt-custom/defaults-applied'):
    import shlex
    return ('test -f ' + shlex.quote(marker) + ' && '
            "test \"$(ubus call network.interface.lan status 2>/dev/null | "
            "jsonfilter -e '@.up' 2>/dev/null)\" = true")
