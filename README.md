# IR Code Converter

A Python script that converts `.ir` infrared remote-control files into one C++ header file: `ir_codes_data.h`.

Place your `.ir` files next to the script, run it, and it automatically combines their IR data into a structured C++ database.

The converter is **not tied to Arduino, ESP32, or any specific development environment**. The generated header does require compatible C++ structure definitions and `PROGMEM` support from your target project.

## Features

- **Automatic file detection** – Finds all `.ir` and `.IR` files in the script's folder.
- **Flexible filenames** – No fixed filenames are required.
- **Automatic categories** – Detects common device types from filenames.
- **Batch conversion** – Processes multiple IR files in one run.
- **Multiple models** – Supports multiple remote models in each file.
- **Protocol handling** – Supports RAW, NEC, and NECext classifications.
- **C++ code generation** – Creates data arrays and lookup tables.
- **Unique identifiers** – Avoids duplicate generated C++ names.
- **Single output** – Combines everything into `ir_codes_data.h`.

## How It Works

The converter looks for `.ir` files in the same folder as `Convert_ir.py`. It does not require specific filenames or a predefined folder structure.

For example:

```text
IR-Project/
├── Convert_ir.py
├── my_devices.ir
├── living_room.ir
├── samsung.ir
├── custom_remote.ir
├── ir_codes.h
└── ir_codes_data.h   # Generated automatically
```

You can use any `.ir` filenames you want.

### Conversion steps

1. Finds all `.ir` and `.IR` files beside the script.
2. Determines a category from each filename.
3. Reads model names and IR commands from each file.
4. Converts the data into C++ arrays and tables.
5. Combines the results into `ir_codes_data.h`.

## Category Detection

The converter uses filename keywords to recognize common categories.

| Filename contains | Category |
|---|---|
| `aircon`, `air_con`, `air-`, `ac_` | AC |
| `projector`, `proj` | PROJECTOR |
| `fan` | FAN |
| `led` | LED |
| `audio`, `sound`, `speaker` | AUDIO |
| `tv`, `television` | TV |

If no keyword matches, the filename (without `.ir`) becomes the category name.

Examples:

```text
aircon.ir          → AC
projectors.ir      → PROJECTOR
fans.ir            → FAN
my_devices.ir      → MY_DEVICES
custom_remote.ir   → CUSTOM_REMOTE
```

Files that resolve to the same category are combined.

## Requirements

- Python 3.x
- No external Python packages
- An `ir_codes.h` file defining the C++ structures used by the generated header

The script uses Python's standard library only.

## Usage

**1.** Put `Convert_ir.py` and your `.ir` files in the same folder.

**2.** Run the script:

```bash
python Convert_ir.py
```

**3.** The script generates:

```text
ir_codes_data.h
```

The generated file includes the converted IR data, device tables, and master category table.

**Note:** Each run replaces the existing `ir_codes_data.h` file.

## Input File Format

The `.ir` files must use the field-based format expected by the parser.

Example:

```text
# Model: Samsung TV
name: Power
type: raw
frequency: 38000
data: 9000 4500 560 560 560 1690 560 560
```

The converter reads these fields:

| Field | Purpose |
|---|---|
| `# Model:` | Remote model name |
| `name` | Command name |
| `type` | Protocol type |
| `frequency` | IR frequency |
| `data` | RAW timing values |
| `address` | Protocol address |
| `command` | Protocol command |

RAW entries use `data`. NEC and NECext entries use `address` and `command`.

## Generated Header

The output file contains:

- **IR data arrays** – Stores RAW timing values or protocol address and command values.
- **Command tables** – Groups commands under each remote model.
- **Device tables** – Groups models under their detected category.
- **Master category table** – Registers all categories in `irCategories`.
- **Category count** – Provides `irCategoryCount` for lookup by firmware.

The generated header includes:

```cpp
#include "ir_codes.h"
```

Your project must provide the required structure definitions and any platform-specific support needed by the generated code.

## Important Notes

- Any `.ir` or `.IR` filename is accepted; filenames are not fixed.
- Only files in the same folder as the Python script are scanned. Subfolders are not searched.
- Input files must follow the expected `.ir` field format.
- Model names must use the `# Model:` header.
- RAW entries need a non-empty `data` field.
- NEC and NECext entries use `address` and `command`.
- Category detection is based on filenames, not file contents.
- Files assigned to the same category are merged.
- The generated header is overwritten every time the script runs.
- This tool converts IR database files. It does not receive or transmit infrared signals.

## Purpose

The goal is to make managing large IR code databases easier.

Instead of manually writing C++ arrays and lookup tables, keep your remote-control codes in `.ir` files and let the converter generate the header automatically.

---

<div align="center">

**by [@nnme.dev](https://tiktok.com/@nnme.dev)** <br> [portfolio](https://nnmestore.pages.dev) · [projects](https://github.com/nnmeexplt?tab=repositories) <br>
leave a star if you found it helpful⭐

</div>
