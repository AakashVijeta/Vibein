import pyaudio

pa = pyaudio.PyAudio()

print("=" * 70)
print("  vibe'n — full audio device list")
print("=" * 70)
print()

for i in range(pa.get_host_api_count()):
    api = pa.get_host_api_info_by_index(i)
    print(f"Host API {i}: {api['name']}")
print()

print(f"{'IDX':<5} {'API':<22} {'IN':<5} {'OUT':<5} {'RATE':<8} NAME")
print("-" * 70)

for i in range(pa.get_device_count()):
    try:
        info = pa.get_device_info_by_index(i)
        api  = pa.get_host_api_info_by_index(info["hostApi"])
        print(
            f"{i:<5} "
            f"{api['name'][:20]:<22} "
            f"{int(info['maxInputChannels']):<5} "
            f"{int(info['maxOutputChannels']):<5} "
            f"{int(info['defaultSampleRate']):<8} "
            f"{info['name']}"
        )
    except Exception as e:
        print(f"{i:<5} ERROR: {e}")

pa.terminate()
print()
print("Paste this output back to vibe'n so we can find your XM4s.")