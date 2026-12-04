from __future__ import annotations

from collections.abc import Sequence

from pi_frame.display.power import NullPower, ScreenPower, VcgencmdPower, make_power


def test_vcgencmd_power_runs_commands() -> None:
    calls: list[Sequence[str]] = []
    power = VcgencmdPower(runner=calls.append)
    power.off()
    power.on()
    assert calls == [["vcgencmd", "display_power", "0"], ["vcgencmd", "display_power", "1"]]


def test_vcgencmd_missing_binary_does_not_crash() -> None:
    def runner(cmd: Sequence[str]) -> None:
        raise FileNotFoundError(cmd[0])

    VcgencmdPower(runner=runner).off()  # logged, not raised


def test_make_power() -> None:
    assert isinstance(make_power("vcgencmd"), VcgencmdPower)
    assert isinstance(make_power("blank"), NullPower)


def test_implementations_satisfy_protocol() -> None:
    powers: list[ScreenPower] = [VcgencmdPower(runner=lambda _: None), NullPower()]
    for p in powers:
        p.off()
        p.on()
