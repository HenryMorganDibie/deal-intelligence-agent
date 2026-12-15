"""The Hetzner host timers: each job named in a timer has a route in the runner script and is installed."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy" / "hetzner"
INSTALLER = (ROOT / ".github" / "workflows" / "hetzner-install-market-timers.yml").read_text()


def test_every_timer_targets_a_job_the_runner_script_knows():
    script = (DEPLOY / "market-cron.sh").read_text()
    for timer in (DEPLOY / "systemd").glob("di-market-*.timer"):
        job = re.search(r"^Unit=di-market@(\w+)\.service", timer.read_text(), re.M).group(1)
        assert f"{job})" in script, f"{timer.name} runs {job}, which market-cron.sh does not handle"
        assert timer.name in INSTALLER, f"{timer.name} is not installed by the installer workflow"
        assert f"di-market-{job}.timer" == timer.name


def test_ingest_runs_at_the_two_daily_slots_in_utc_clear_of_intraday():
    text = (DEPLOY / "systemd" / "di-market-ingest.timer").read_text()
    assert re.findall(r"^OnCalendar=(.+)$", text, re.M) == ["*-*-* 04:11:00 UTC", "*-*-* 16:11:00 UTC"]
    assert "Persistent=true" in text            # a reboot at 04:10 still runs the missed job


def test_ingest_gets_a_long_request_timeout_that_fits_the_service_limit():
    script = (DEPLOY / "market-cron.sh").read_text()
    service = (DEPLOY / "systemd" / "di-market@.service").read_text()
    limit = int(re.search(r"TimeoutStartSec=(\d+)", service).group(1))
    exec_timeout = int(re.search(r'DI_EXEC_TIMEOUT:=(\d+)', script).group(1))
    lock_wait = int(re.search(r'DI_LOCK_WAIT:=(\d+)', script).group(1))
    attempts = int(re.search(r'DI_ATTEMPTS:=(\d+)', script).group(1))
    assert exec_timeout >= 600
    assert lock_wait + attempts * exec_timeout < limit


def test_runner_script_is_valid_bash():
    assert subprocess.run(["bash", "-n", str(DEPLOY / "market-cron.sh")]).returncode == 0
