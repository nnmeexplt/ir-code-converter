#!/usr/bin/env python3
"""
convert_ir.py — batch converter.

Drop your .ir files in the SAME FOLDER as this script, run:

    python convert_ir.py

It reads every *.ir file in the folder, converts each one to a
category (AC, TV, PROJECTOR, FAN, LED, AUDIO, ...), and writes a
single ir_codes_data.h to the same folder.

Category name is taken from the .ir filename:
    aircon.ir       -> AC
    projectors.ir   -> PROJECTOR
    fans.ir         -> FAN
    leds.ir         -> LED
    audio.ir        -> AUDIO
    tv.ir           -> TV

Unrecognized filenames use the uppercased filename as the category,
so 'air_conditioner_units.ir' -> 'AIR_CONDITIONER_UNITS'.
"""

import os, sys, re, glob

HEADER_BEGIN = '// === AUTO-GENERATED BEGIN ==='
HEADER_END   = '// === AUTO-GENERATED END ==='

# Global sets of already-used C++ identifiers (across all categories).
# This prevents ANY duplicate symbol from being emitted.
USED_ARRAY_NAMES    = set()   # every 'const uint16_t XXX[] PROGMEM' name
USED_CODE_TABLE     = set()   # every 'IrCodeEntry XXX_CODES[]' name
USED_DEVICE_TABLE   = set()   # every 'IrDeviceEntry XXXDevices[]' name
USED_CATEGORY_TABLE = set()   # every 'IrCategoryEntry' entry's table name

# filename keyword -> category name (first match wins, case-insensitive)
CATEGORY_HINTS = [
    ('aircon',    'AC'),
    ('air_con',   'AC'),
    ('air-',      'AC'),
    ('ac_',       'AC'),
    ('_ac.',      'AC'),
    ('ac.',       'AC'),
    ('projector', 'PROJECTOR'),
    ('proj',      'PROJECTOR'),
    ('fan',       'FAN'),
    ('led',       'LED'),
    ('audio',     'AUDIO'),
    ('sound',     'AUDIO'),
    ('speaker',   'AUDIO'),
    ('tv',        'TV'),
    ('television','TV'),
]


def sanitize(name):
    s = re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_').upper()
    if not s:
        s = 'UNKNOWN'
    if s[0].isdigit():
        s = 'X' + s
    return s


def unique_name(base, used_set):
    """Return base, or base_2 / base_3 / ... — first value not in used_set.
    Adds the result to used_set so it can't be picked again."""
    candidate = base
    n = 2
    while candidate in used_set:
        candidate = f'{base}_{n}'
        n += 1
    used_set.add(candidate)
    return candidate


def guess_category_from_filename(filename):
    lower = filename.lower()
    for keyword, cat in CATEGORY_HINTS:
        if keyword in lower:
            return cat
    base = os.path.splitext(filename)[0]
    return sanitize(base)


def parse_ir(path):
    models = []
    current_model = "Unnamed Model"
    current_codes = []
    pending = {}

    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if line.startswith('#'):
                m = re.match(r'#\s*Model:\s*(.+)', line, re.I)
                if m:
                    if current_codes:
                        models.append((current_model, current_codes))
                        current_codes = []
                    current_model = m.group(1).strip()
                continue
            if ':' not in line:
                continue
            key, val = line.split(':', 1)
            key = key.strip().lower()
            val = val.strip()
            pending[key] = val
            if key == 'data' or (key == 'command' and 'command' in pending):
                name = pending.get('name')
                proto = pending.get('type', 'raw').lower()
                try:
                    freq = int(pending.get('frequency', '38000'))
                except ValueError:
                    freq = 38000
                addr = pending.get('address', '')
                cmd = pending.get('command', '')
                data = pending.get('data', '')
                if name:
                    current_codes.append((name, proto, freq, data, addr, cmd))
                pending = {}

    if current_codes:
        models.append((current_model, current_codes))
    return models


def emit_category_block(models, category):
    """Return the C++ text for one category. All emitted identifiers are
    added to the global USED_* sets, so no other category can collide."""
    cat_san = sanitize(category)
    out = []
    out.append(f'// === CATEGORY: {category} ({len(models)} models) ===')
    out.append('')

    # ---- device (model) table names, unique across the whole file ----
    device_names = []
    for model_name, _ in models:
        base = f'{cat_san}_{sanitize(model_name)}'
        dev = unique_name(base, USED_DEVICE_TABLE)
        device_names.append(dev)

    # ---- per-device code arrays + IrCodeEntry tables ----
    for idx, (model_name, codes) in enumerate(models):
        dev = device_names[idx]
        out.append(f'// ---- {category} model: {model_name} ----')

        code_arrs = []
        for (cname, proto, freq, data, addr, cmd) in codes:
            # Unique C++ identifier for the uint16_t data array
            base_arr = f'{dev}_{sanitize(cname)}'
            arr = unique_name(base_arr, USED_ARRAY_NAMES)

            code_arrs.append((cname, proto, freq, arr))

            if proto == 'raw':
                nums = data.split()
                if not nums:
                    out.append(f'// (skipped "{cname}": empty data)')
                    out.append('')
                    continue
                out.append(f'const uint16_t {arr}[] PROGMEM = {{')
                for i in range(0, len(nums), 16):
                    chunk = ', '.join(nums[i:i+16])
                    comma = ',' if i + 16 < len(nums) else ''
                    out.append(f'  {chunk}{comma}')
                out.append('};')
            else:
                a = addr.split()
                c = cmd.split()
                try:
                    av = int(a[0], 16) if a else 0
                except ValueError:
                    av = 0
                try:
                    cv = int(c[0], 16) if c else 0
                except ValueError:
                    cv = 0
                out.append(f'const uint16_t {arr}[] PROGMEM = {{')
                out.append(f'  0x{av:04X}, 0x{cv:04X}')
                out.append('};')
            out.append('')

        # Unique IrCodeEntry table name
        code_table_name = unique_name(f'{dev}_CODES', USED_CODE_TABLE)

        out.append(f'const IrCodeEntry {code_table_name}[] = {{')
        for (cname, proto, freq, arr) in code_arrs:
            if proto == 'raw':
                pl = 'raw'
            elif proto == 'necext':
                pl = 'NECext'
            else:
                pl = 'NEC'
            # escape any embedded quotes / backslashes in the display name
            safe_cname = cname.replace('\\', '\\\\').replace('"', '\\"')
            out.append(
                f'  {{ "{safe_cname}", "{pl}", {freq}, {arr}, '
                f'sizeof({arr}) / sizeof({arr}[0]) }},'
            )
        out.append('};')
        out.append('')

    # ---- IrDeviceEntry table for this category ----
    device_table_name = unique_name(f'{cat_san}Devices', USED_DEVICE_TABLE)

    out.append(f'const IrDeviceEntry {device_table_name}[] = {{')
    for idx, (model_name, _) in enumerate(models):
        dev = device_names[idx]
        # find the IrCodeEntry name that was assigned to this device
        # (it's the first one in USED_CODE_TABLE starting with dev + "_CODES")
        # We saved it implicitly by using unique_name earlier, so just re-derive:
        # safer: reconstruct with the same logic as above.
        # Instead of re-deriving, walk back: the last-inserted code table for
        # this dev is unique because unique_name guarantees one per dev.
        # But we didn't store it in a parallel array — fix that here.
        pass  # (handled below by code_table_names)

    # We need the actual IrCodeEntry names, so recompute the per-device list.
    # To keep it simple, do the emission in two passes instead.

    out.pop()  # remove the temporary trailer we just appended
    # Build per-device code-table names in the same order as device_names
    code_table_names = []
    for idx, _ in enumerate(models):
        # We already reserved a code table name in the first loop. Recompute
        # deterministically: it's the one that was generated from {dev}_CODES.
        dev = device_names[idx]
        # Walk the used set to find it (it must be there).
        # Since names are unique, and dev_CODES was added, this is safe:
        # find the entry that starts with dev + "_CODES"
        match = next(
            (n for n in USED_CODE_TABLE if n == f'{dev}_CODES' or
                                          n.startswith(f'{dev}_CODES_')),
            None
        )
        code_table_names.append(match if match else f'{dev}_CODES')

    out.append(f'const IrDeviceEntry {device_table_name}[] = {{')
    for idx, (model_name, _) in enumerate(models):
        ctn = code_table_names[idx]
        safe_name = model_name.replace('\\', '\\\\').replace('"', '\\"')
        out.append(
            f'  {{ "{safe_name}", {ctn}, '
            f'sizeof({ctn}) / sizeof({ctn}[0]) }},'
        )
    out.append('};')
    out.append('')
    return '\n'.join(out), device_table_name


def build_header(categories):
    """categories: list of (category_name, cpp_block, device_table_name)"""
    out = []
    out.append('#ifndef IR_CODES_DATA_H')
    out.append('#define IR_CODES_DATA_H')
    out.append('')
    out.append('#include "ir_codes.h"')
    out.append('')
    out.append('// ============================================================')
    out.append('//  AUTO-GENERATED — do not edit by hand')
    out.append('// ============================================================')
    out.append('')
    out.append(HEADER_BEGIN)
    out.append('')

    for cat_name, block, _table in categories:
        out.append(block)

    out.append('// === MASTER CATEGORY TABLE ===')
    out.append('const IrCategoryEntry irCategories[] = {')
    for cat_name, _block, table in categories:
        out.append(
            f'  {{ "{cat_name}", {table}, '
            f'sizeof({table}) / sizeof({table}[0]) }},'
        )
    out.append('};')
    out.append('const uint8_t irCategoryCount =')
    out.append('    sizeof(irCategories) / sizeof(irCategories[0]);')
    out.append('')
    out.append(HEADER_END)
    out.append('')
    out.append('#endif // IR_CODES_DATA_H')
    return '\n'.join(out)


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    ir_files = sorted(glob.glob(os.path.join(script_dir, '*.ir')) +
                      glob.glob(os.path.join(script_dir, '*.IR')))

    if not ir_files:
        print(f"[error] no .ir files found in {script_dir}")
        print("        drop your .ir files next to this script and rerun.")
        sys.exit(1)

    print(f"[i] scanning {script_dir}")
    print(f"[i] found {len(ir_files)} .ir file(s):")
    for p in ir_files:
        print(f"      {os.path.basename(p)}")

    detected = []
    seen_cats = {}
    for p in ir_files:
        fname = os.path.basename(p)
        cat = guess_category_from_filename(fname)
        if cat in seen_cats:
            print(f"[!] warning: {fname} -> {cat} (already used by {seen_cats[cat]})")
            print(f"    both files will be merged into the same category")
        else:
            seen_cats[cat] = fname
        detected.append((p, cat))

    grouped = {}
    for p, cat in detected:
        print(f"\n[i] parsing {os.path.basename(p)} -> {cat}")
        try:
            models = parse_ir(p)
        except Exception as e:
            print(f"[error] {p}: {e}")
            continue
        if not models:
            print(f"    no models found, skipping")
            continue
        for name, codes in models:
            print(f"      {name} ({len(codes)} codes)")
        grouped.setdefault(cat, []).extend(models)

    if not grouped:
        print("\n[error] nothing to convert")
        sys.exit(1)

    categories = []
    for cat_name in sorted(grouped.keys()):
        models = grouped[cat_name]
        print(f"\n[i] building category {cat_name} ({len(models)} models)")
        block, table_name = emit_category_block(models, cat_name)
        categories.append((cat_name, block, table_name))

    header = build_header(categories)
    out_path = os.path.join(script_dir, 'ir_codes_data.h')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(header)

    size_kb = os.path.getsize(out_path) / 1024
    print(f"\n[ok] wrote {out_path} ({size_kb:.1f} KB)")
    print(f"     categories: {[c for c, _, _ in categories]}")
    print()
    print("Now copy ir_codes_data.h into your project folder,")
    print("overwrite the old one, and compile.")


if __name__ == '__main__':
    main()