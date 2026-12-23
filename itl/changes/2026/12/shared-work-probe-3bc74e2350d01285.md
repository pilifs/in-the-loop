# Repair the probe of shared work

The probe declares its kinds in a file now, like everybody has to. The commit that changed this had left its race and its decisions broken.

- [work_probe.py](../../../../engine/tools/work_probe.py)

```json
{
  "evidence": {
    "engine/tools/work_probe.py": "5bc2c9dd36830ae6ca5f4f5c49251826fef20945234fe881dbf34bded5a35c09"
  },
  "id": "shared-work-probe",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The probe declares its kinds in a file now, like everybody has to. The commit that changed this had left its race and its decisions broken.",
  "title": "Repair the probe of shared work"
}
```
