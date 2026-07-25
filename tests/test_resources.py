from benchrun.resources import NvidiaMemorySampler


def test_disabled_nvidia_sampler_is_a_noop():
    sampler = NvidiaMemorySampler(enabled=False)

    sampler.start()
    sampler.stop()

    assert sampler.as_dict() == {"baseline_vram_mb": None, "peak_vram_mb": None}
