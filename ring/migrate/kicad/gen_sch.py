# LYRA ring v2 schematic generator (HBO ring: rigid island + lens disc + flex tail).
# v2 changes vs v1: touch pads + LED moved to the lens disc PCB (reached by 4 pogo pins P1-P4),
# battery + motor pads moved to the flex tail (pressure pads TP_F*), charge current 10 mA for a
# ~15 mAh curved cell (R30 100k).
# The whole circuit lives in PARTS below as data: every pin -> net, plus value,
# footprint and LCSC number. Running this writes lyra_ring.kicad_sch + .kicad_pro;
# connections are made with net labels at each pin, so the netlist is exactly PARTS.
#
# Sources: Espressif ESP32-C3 schematic checklist (power, EN RC, crystal, RF CLC,
# strapping, USB), TDSEMIC TTP223-BA6-TD datasheet (pinout + app circuit), TOPPOWER
# TP4054 datasheet (pinout, I = 1000 V / R_PROG), ST LSM6DS3TR-C datasheet (pinout,
# I2C mode), Walsin RFANT3216120A5T datasheet (6.8 nH series match, 6x6 mm keep-out).
import sys, os, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sexp import Sym, dump, find
from libs import get, pins

PROJECT = 'lyra_ring'
ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, 'lyra-ring-root'))
U = lambda *k: str(uuid.uuid5(uuid.NAMESPACE_URL, 'lyra:' + ':'.join(map(str, k))))   # stable uuids

FP_R = 'Resistor_SMD:R_0402_1005Metric'
FP_C = 'Capacitor_SMD:C_0402_1005Metric'
FP_C6 = 'Capacitor_SMD:C_0603_1608Metric'
FP_C8 = 'Capacitor_SMD:C_0805_2012Metric'
FP_L = 'Inductor_SMD:L_0402_1005Metric'
FP_TP = 'lyra:BarePad_D1.0'                 # bare copper pads drawn by gen_pcb.py (no part placed)

# (ref, lib, symbol, value, footprint, LCSC, {pin: net}, dnp)
PARTS = []
def P(ref, lib, sym, val, fp, lcsc, nets, dnp=False):
    PARTS.append((ref, lib, sym, val, fp, lcsc, nets, dnp))
def R(ref, val, lcsc, a, b, dnp=False): P(ref, 'Device', 'R_Small', val, FP_R, lcsc, {'1': a, '2': b}, dnp)
def C(ref, val, lcsc, a, b, fp=FP_C, dnp=False): P(ref, 'Device', 'C_Small', val, fp, lcsc, {'1': a, '2': b}, dnp)
def TP(ref, net, fp=FP_TP): P(ref, 'Connector', 'TestPoint', net, fp, '', {'1': net})

NC = None
# ---------------------------------------------------------------- MCU
P('U1', 'MCU_Espressif', 'ESP32-C3', 'ESP32-C3FH4', 'Package_DFN_QFN:QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm', 'C2858491', {
    '1': 'RF_CHIP', '2': 'VDD3P3', '3': 'VDD3P3',
    '4': 'TOUCH_L', '5': 'TOUCH_R',            # GPIO0/1: deep-sleep wake capable
    '6': 'GPIO2_PU', '7': 'EN', '8': 'IMU_INT1',  # GPIO3: IMU wake
    '9': 'VBAT_SENSE',                         # GPIO4 = ADC1_CH4
    '10': 'MOTOR_PWM',                         # GPIO5
    '11': '3V3', '12': 'SDA', '13': 'SCL',     # GPIO6/7 = same I2C pins as the SuperMini firmware
    '14': 'GPIO8_PU', '15': 'BOOT', '16': 'LED_PWM',   # GPIO10
    '17': '3V3', '18': 'VDD_SPI',
    '19': NC, '20': NC, '21': NC, '22': NC, '23': NC, '24': NC,   # in-package flash
    '25': 'USB_DN', '26': 'USB_DP', '27': 'CHRG_N', '28': NC,     # U0TXD unused: logs + flashing over USB
    '29': 'XTAL_N', '30': 'XTAL_P', '31': '3V3', '32': '3V3', '33': 'GND'})
# power pins decoupling (checklist: 0.1 uF at each, 10 uF on VDD3P3, 1 uF on VDD_SPI)
P('FB1', 'Device', 'FerriteBead_Small', '120R@100MHz 2A', 'Inductor_SMD:L_0402_1005Metric', 'C88970', {'1': '3V3', '2': 'VDD3P3'})   # v2: 0402 (BLM15PX121SN1D) for area
C('C1', '10uF', 'C15525', 'VDD3P3', 'GND')      # v2: 0402 10 uF 6.3 V (height)
C('C2', '100nF', 'C1525', 'VDD3P3', 'GND')
C('C3', '100nF', 'C1525', '3V3', 'GND')   # VDDA 31/32
C('C4', '1uF', 'C52923', '3V3', 'GND')     # VDDA
C('C5', '100nF', 'C1525', '3V3', 'GND')   # VDD3P3_RTC
C('C6', '100nF', 'C1525', '3V3', 'GND')   # VDD3P3_CPU
C('C7', '1uF', 'C52923', 'VDD_SPI', 'GND')
# BLE burst reservoir on the 3V3 rail (30 mAh cell sags on TX bursts)
C('C8', '22uF', 'C59461', '3V3', 'GND', FP_C6)   # v2: 0603 22 uF 6.3 V (0.9 mm instead of 1.35)
C('C9', '22uF', 'C59461', '3V3', 'GND', FP_C6)
# EN RC (10k / 1uF), strapping pull-ups (GPIO2, GPIO8 = 1; GPIO9 = 1 for SPI boot)
R('R1', '10k', 'C25744', '3V3', 'EN')
C('C11', '1uF', 'C52923', 'EN', 'GND')
R('R2', '10k', 'C25744', '3V3', 'GPIO2_PU')
R('R3', '10k', 'C25744', '3V3', 'GPIO8_PU')
R('R4', '10k', 'C25744', '3V3', 'BOOT')
# USB serial/JTAG (programming before the ring is closed): direct to pads (the checklist's
# 22R are only "reserve" footprints; dropped for board area)
# 40 MHz crystal, direct to XTAL_P/N (budget: no series part); CL 15 pF -> 2x22 pF
P('Y1', 'Device', 'Crystal_GND24', '40MHz 15pF +-10ppm', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', 'C252256',
  {'1': 'XTAL_P', '2': 'GND', '3': 'XTAL_N', '4': 'GND'})
C('C12', '22pF', 'C1555', 'XTAL_P', 'GND')
C('C13', '22pF', 'C1555', 'XTAL_N', 'GND')
# RF (area budget): chip antenna (6x6 mm keep-out vs 15.5x7.6 printed) with the Walsin
# 6.8 nH series match; chip pin -> 50R line -> L3 -> antenna. Second antenna pad is a
# mechanical solder terminal only.
P('L3', 'Device', 'L_Small', '6.8nH', FP_L, 'C32041', {'1': 'RF_CHIP', '2': 'ANT_FEED'})
P('AE1', 'Device', 'Antenna_Chip', 'RFANT3216120A5T', 'RF_Antenna:Johanson_2450AT18x100', 'C127629',
  {'1': 'ANT_FEED', '2': None})

# ---------------------------------------------------------------- IMU (I2C, 0x6A)
P('U2', 'Sensor_Motion', 'LSM6DS3', 'LSM6DS3TR-C', 'Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y', 'C967633', {
    '1': 'GND', '2': 'GND', '3': 'GND', '4': 'IMU_INT1', '5': '3V3', '6': 'GND', '7': 'GND',
    '8': '3V3', '9': NC, '10': NC, '11': NC, '12': '3V3', '13': 'SCL', '14': 'SDA'})
C('C16', '100nF', 'C1525', '3V3', 'GND')   # VDD
C('C17', '100nF', 'C1525', '3V3', 'GND')   # VDDIO
R('R8', '4.7k', 'C25900', '3V3', 'SDA')
R('R9', '4.7k', 'C25900', '3V3', 'SCL')

# ---------------------------------------------------------------- touch L / R (TTP223-BA6-TD)
TTP = 'TTP223'
for side, n in (('L', 3), ('R', 4)):
    P(f'U{n}', 'lyra', TTP, 'TTP223-BA6-TD', 'Package_TO_SOT_SMD:SOT-23-6', 'C42422127', {
        '1': f'TOUCH_{side}', '2': 'GND', '3': f'TPAD_{side}', '4': 'GND',      # SLH=0: active high
        '5': '3V3', '6': 'GND'})                                                # STG=0: momentary
    base = 10 if side == 'L' else 20
    # app-circuit R1 (1k out) and Rs (100R in) are optional per the datasheet: dropped for area
    if side == 'R':
        # U3 (left) has no room for its own cap: it sits 4 mm from the LDO's 2 x 22 uF on the same
        # 3V3 trace and draws microamps; a cap that can't be placed next to the pin does nothing
        C(f'C{base+31}', '100nF', 'C1525', '3V3', 'GND')

# ---------------------------------------------------------------- power
TP('TP_CHGP', 'CHG_IN', 'lyra:BarePad_D2.5')
TP('TP_CHGN', 'GND', 'lyra:BarePad_D2.5')
P('D2', 'Device', 'D_Schottky_Small', 'PMEG3005EL', 'Diode_SMD:D_SOD-882', 'C282565', {'1': 'VCHG', '2': 'CHG_IN'})  # reverse polarity (v2: SOD-882)
C('C30', '1uF', 'C52923', 'VCHG', 'GND')
P('U5', 'Battery_Management', 'LTC4054ES5-4.2', 'TP4054-42-SOT25R', 'Package_TO_SOT_SMD:SOT-23-5', 'C32574', {
    '1': 'CHRG_N', '2': 'GND', '3': 'VBAT', '4': 'VCHG', '5': 'PROG'})
R('R30', '100k', 'C25741', 'PROG', 'GND')       # I = 1000 V / 100k = ~10 mA (0.67C for a 15 mAh cell)
# CHRG_N open-drain. External 10k pull-up REQUIRED: after a charge ends the TP4054 keeps a weak
# 8-35 uA pull-down on CHRG (datasheet); against the ESP32's 45k internal pull-up that sits at
# ~1.7-2.9 V, below VIH 2.475 V -> 'still charging' forever. With 10k: >= 2.95 V.
R('R31', '10k', 'C25744', '3V3', 'CHRG_N')
C('C31', '10uF', 'C15525', 'VBAT', 'GND')       # v2: 0402
# flex tail (battery tabs + motor springs press on its far pads): its near end lies on the cavity
# ledge under the island's +x edge, pads up, clamped against these gold pads by the island (the 4 pogo
# pins push the island down ~4 N). No connector part.
TP('TP_FG', 'GND', 'lyra:BarePad_0.7x1.1')
TP('TP_FV', 'VBAT', 'lyra:BarePad_0.7x1.1')
TP('TP_FM', 'MOTOR_N', 'lyra:BarePad_0.7x1.1')
# v2: TI TPS7A20L33PDQNR, X2SON-4 1x1 mm, 0.4 mm tall (fits under the island anywhere). Pins from the TI
# datasheet (SBVS338H, X2SON column): 1 OUT, 2 GND, 3 EN, 4 IN, thermal pad 5 -> GND (allowed). EN tied to IN = always on (the 500k EN pull-down is then disconnected). Iq 6.5 uA, 300 mA.
P('U6', 'lyra', 'LDO_X2SON4', 'TPS7A20L33PDQNR', 'Package_SON:Texas_X2SON-4_1x1mm_P0.65mm', 'C22445532', {
    '1': '3V3', '2': 'GND', '3': 'VBAT', '4': 'VBAT', '5': 'GND'})
C('C32', '1uF', 'C52923', 'VBAT', 'GND')
# battery sense: 1M/1M -> GPIO4, 100 nF filter (checklist: ADC1 + 0.1 uF)
R('R32', '1M', 'C26083', 'VBAT', 'VBAT_SENSE')
R('R33', '1M', 'C26083', 'VBAT_SENSE', 'GND')
C('C33', '100nF', 'C1525', 'VBAT_SENSE', 'GND')

# ---------------------------------------------------------------- motor (LCM04084521-B1 on the flex tail, low-side switch)
# v2: Diodes DMN2300UFB4-7B, X2-DFN1006-3 (0.4 mm): 1 G, 2 S, 3 D; 175 mOhm at 4.5 V, Vth 0.95 V max -> fully on at 3.3 V
P('Q1', 'Transistor_FET', 'AO3400A', 'DMN2300UFB4-7B', 'Package_DFN_QFN:Diodes_DFN1006-3', 'C154728', {'1': 'MOTOR_G', '2': 'GND', '3': 'MOTOR_N'})
R('R40', '100R', 'C25076', 'MOTOR_PWM', 'MOTOR_G')
R('R41', '10k', 'C25744', 'MOTOR_G', 'GND')
P('D1', 'Device', 'D_Small', 'BAS16L', 'Diode_SMD:D_SOD-882', 'C99382', {'1': 'VBAT', '2': 'MOTOR_N'})   # flyback (v2: SOD-882, 0.5 mm)

# ---------------------------------------------------------------- emblem LED (active HIGH on the ring)
R('R50', '33R', 'C25105', 'LED_PWM', 'LED_A')
# LED1 + touch half-rings live on the lens disc PCB; 4 pogo pins (BWCD-L3W2.0H1.0, 3 mm, 1 mm
# travel) on the island press on the disc's underside pads
for n, net_ in ((1, 'TPAD_L'), (2, 'TPAD_R'), (3, 'LED_A'), (4, 'GND')):
    P(f'P{n}', 'Connector_Generic', 'Conn_01x01', 'pogo ' + net_, 'lyra:Pogo_BWCD_D2.0', 'C2988082', {'1': net_})

# ---------------------------------------------------------------- programming pads (flash before closing the ring)
for net in ('3V3', 'GND', 'USB_DP', 'USB_DN', 'EN', 'BOOT'):
    TP('TP_' + net, net)

# nets that need a PWR_FLAG (driven by passives / external sources)
PWR_FLAGS = ['GND', 'VCHG', 'VDD3P3', 'CHG_IN']   # VBAT is driven by U5 BAT


# ======================================================================= writer
def ttp223_symbol():
    """Custom symbol: TTP223-BA6-TD pinout from the TDSEMIC datasheet."""
    pl = [('1', 'OUT', 'output', -7.62, 2.54, 0), ('2', 'GND', 'power_in', -7.62, 0, 0),
          ('3', 'SO', 'input', -7.62, -2.54, 0), ('4', 'SLH', 'input', 7.62, -2.54, 180),
          ('5', 'VDD', 'power_in', 7.62, 0, 180), ('6', 'STG', 'input', 7.62, 2.54, 180)]
    body = [Sym('symbol'), 'TTP223_0_1',
            [Sym('rectangle'), [Sym('start'), -5.08, 5.08], [Sym('end'), 5.08, -5.08],
             [Sym('stroke'), [Sym('width'), 0.254], [Sym('type'), Sym('default')]], [Sym('fill'), [Sym('type'), Sym('background')]]]]
    pinsx = [Sym('symbol'), 'TTP223_1_1']
    for num, name, et, x, y, rot in pl:
        pinsx.append([Sym('pin'), Sym(et), Sym('line'), [Sym('at'), x, y, rot], [Sym('length'), 2.54],
                      [Sym('name'), name, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]],
                      [Sym('number'), num, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]]])
    props = [[Sym('property'), k, v, [Sym('at'), 0, y, 0], [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]] + ([[Sym('hide'), Sym('yes')]] if h else [])]
             for k, v, y, h in (('Reference', 'U', 7.62, False), ('Value', 'TTP223', -7.62, False),
                                ('Footprint', 'Package_TO_SOT_SMD:SOT-23-6', 0, True), ('Datasheet', '', 0, True),
                                ('Description', 'TTP223-BA6-TD single-key capacitive touch IC', 0, True))]
    return [Sym('symbol'), 'TTP223', [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')],
            [Sym('on_board'), Sym('yes')]] + props + [body, pinsx]

def ldo_symbol():
    """Custom symbol: TPS7A20 X2SON-4 (DQN) pinout from the TI datasheet."""
    pl = [('4', 'IN', 'power_in', -7.62, 2.54, 0), ('3', 'EN', 'input', -7.62, -2.54, 0),
          ('1', 'OUT', 'power_out', 7.62, 2.54, 180), ('2', 'GND', 'power_in', 0, -7.62, 90),
          ('5', 'EP', 'passive', 2.54, -7.62, 90)]
    body = [Sym('symbol'), 'LDO_X2SON4_0_1',
            [Sym('rectangle'), [Sym('start'), -5.08, 5.08], [Sym('end'), 5.08, -5.08],
             [Sym('stroke'), [Sym('width'), 0.254], [Sym('type'), Sym('default')]], [Sym('fill'), [Sym('type'), Sym('background')]]]]
    pinsx = [Sym('symbol'), 'LDO_X2SON4_1_1']
    for num, name, et, x, y, rot in pl:
        pinsx.append([Sym('pin'), Sym(et), Sym('line'), [Sym('at'), x, y, rot], [Sym('length'), 2.54],
                      [Sym('name'), name, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]],
                      [Sym('number'), num, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]]])
    props = [[Sym('property'), k, v, [Sym('at'), 0, y, 0], [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]] + ([[Sym('hide'), Sym('yes')]] if h else [])]
             for k, v, y, h in (('Reference', 'U', 7.62, False), ('Value', 'LDO_X2SON4', -10.16, False),
                                ('Footprint', 'Package_SON:Texas_X2SON-4_1x1mm_P0.65mm', 0, True), ('Datasheet', '', 0, True),
                                ('Description', 'TPS7A20 300 mA LDO, X2SON-4 (DQN)', 0, True))]
    return [Sym('symbol'), 'LDO_X2SON4', [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')],
            [Sym('on_board'), Sym('yes')]] + props + [body, pinsx]

def libsym(lib, name):
    if lib == 'lyra': return {'TTP223': ttp223_symbol, 'LDO_X2SON4': ldo_symbol}[name]()
    return get(lib, name)

def prop(k, v, x, y, hide=False):
    eff = [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]
    if hide: eff.append([Sym('hide'), Sym('yes')])
    return [Sym('property'), k, v, [Sym('at'), round(x, 2), round(y, 2), 0], eff]

def glabel(net, x, y, ang, just, uid):
    """global label: net name has no '/<sheet>' prefix, so it matches the PCB's net names exactly"""
    j = [e for e in just if not (isinstance(e, Sym) and str(e) in ('top', 'bottom'))]
    return [Sym('global_label'), net, [Sym('shape'), Sym('passive')], [Sym('at'), x, y, ang],
            [Sym('effects'), [Sym('font'), [Sym('size'), 1.0, 1.0]], j], [Sym('uuid'), uid],
            [Sym('property'), 'Intersheetrefs', '${INTERSHEET_REFS}', [Sym('at'), x, y, 0],
             [Sym('effects'), [Sym('font'), [Sym('size'), 1.0, 1.0]], [Sym('hide'), Sym('yes')]]]]

def libprop(s, key, val, x, y):
    for p in find(s, 'property'):
        if p[1] == key:
            at = find(p, 'at')[0]
            px, py = float(at[1]), float(at[2]); rot = float(at[3]) if len(at) > 3 else 0
            eff = [e for e in find(p, 'effects')] or [[Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]]
            eff = [i for i in eff[0] if not (isinstance(i, list) and i and i[0] == 'hide')]
            return [Sym('property'), key, val, [Sym('at'), round(x + px, 2), round(y - py, 2), rot], eff]
    return prop(key, val, x, y - 6)

def build():
    refs = [p[0] for p in PARTS]
    dup = {r for r in refs if refs.count(r) > 1}
    if dup: raise SystemExit(f'duplicate references: {sorted(dup)}')
    used = {}
    for p in PARTS: used[(p[1], p[2])] = None
    used[('power', 'PWR_FLAG')] = None
    lib_symbols = [Sym('lib_symbols')]
    symdefs = {}
    for lib, name in used:
        s = libsym(lib, name)
        symdefs[(lib, name)] = s
        e = [Sym('symbol'), f'{lib}:{name}'] + s[2:]
        lib_symbols.append(e)

    items = []
    # grid placement: one cell per part
    COLW, ROWH, X0, Y0 = 50.8, 30.48, 25.4, 25.4
    big = {'U1': (60, 90, 120, 120)}
    col = row = 0
    def cell():
        nonlocal col, row
        x, y = X0 + 200 + col * COLW, Y0 + row * ROWH
        col += 1
        if col == 6: col, row = 0, row + 1
        return x, y
    for ref, lib, name, val, fp, lcsc, nets, dnp in PARTS:
        if ref in big: x, y = big[ref][0] + 60, big[ref][1]
        else: x, y = cell()
        x, y = round(x / 2.54) * 2.54, round(y / 2.54) * 2.54
        s = symdefs[(lib, name)]
        inst = [Sym('symbol'), [Sym('lib_id'), f'{lib}:{name}'], [Sym('at'), x, y, 0], [Sym('unit'), 1],
                [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes' if lcsc else 'no')], [Sym('on_board'), Sym('yes')],
                [Sym('dnp'), Sym('yes' if dnp else 'no')], [Sym('uuid'), U('sym', ref)],
                libprop(s, 'Reference', ref, x, y), libprop(s, 'Value', val, x, y),
                prop('Footprint', fp, x, y, True), prop('Datasheet', '', x, y, True)] + \
               ([prop('LCSC', lcsc, x, y, True)] if lcsc else [])
        for pn in pins(s):
            inst.append([Sym('pin'), pn['num'], [Sym('uuid'), U('pin', ref, pn['num'])]])
        inst.append([Sym('instances'), [Sym('project'), PROJECT, [Sym('path'), '/' + ROOT, [Sym('reference'), ref], [Sym('unit'), 1]]]])
        items.append(inst)
        seen = set()
        for pn in pins(s):
            px, py = x + pn['x'], y - pn['y']
            if (round(px, 2), round(py, 2)) in seen: continue
            seen.add((round(px, 2), round(py, 2)))
            net = nets.get(pn['num'], 'MISSING')
            if net == 'MISSING': raise SystemExit(f'{ref} pin {pn["num"]} ({pn["name"]}) not assigned')
            if net is None:
                items.append([Sym('no_connect'), [Sym('at'), round(px, 2), round(py, 2)], [Sym('uuid'), U('nc', ref, pn['num'])]])
                continue
            ang = (pn['rot'] + 180) % 360
            just = [Sym('justify'), Sym('left'), Sym('bottom')] if ang in (0, 90) else [Sym('justify'), Sym('right'), Sym('bottom')]
            if ang == 180: ang_w = 0
            elif ang == 270: ang_w = 90
            else: ang_w = ang
            items.append(glabel(net, round(px, 2), round(py, 2), ang_w, just, U('lbl', ref, pn['num'])))
        for k in nets:
            if k not in {p['num'] for p in pins(s)}: raise SystemExit(f'{ref}: pin {k} not in symbol')
    # power flags
    for i, net in enumerate(PWR_FLAGS):
        x, y = 25.4 + i * 15.24, 279.4
        inst = [Sym('symbol'), [Sym('lib_id'), 'power:PWR_FLAG'], [Sym('at'), x, y, 0], [Sym('unit'), 1],
                [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')],
                [Sym('dnp'), Sym('no')], [Sym('uuid'), U('flag', net)],
                prop('Reference', f'#FLG0{i+1}', x, y + 3, True), prop('Value', 'PWR_FLAG', x, y - 4),
                prop('Footprint', '', x, y, True), prop('Datasheet', '', x, y, True),
                [Sym('pin'), '1', [Sym('uuid'), U('flagpin', net)]],
                [Sym('instances'), [Sym('project'), PROJECT, [Sym('path'), '/' + ROOT, [Sym('reference'), f'#FLG0{i+1}'], [Sym('unit'), 1]]]]]
        items.append(inst)
        items.append(glabel(net, x, y, 270, [Sym('justify'), Sym('right')], U('flaglbl', net)))
    sch = [Sym('kicad_sch'), [Sym('version'), 20250114], [Sym('generator'), 'eeschema'], [Sym('generator_version'), '9.0'],
           [Sym('uuid'), ROOT], [Sym('paper'), 'A2'],
           [Sym('title_block'), [Sym('title'), 'LYRA ring v2 (HBO ring, ESP32-C3)'], [Sym('date'), '2026-10-11'], [Sym('rev'), '0.2'],
            [Sym('comment'), 1, 'Generated by gen_sch.py - edit PARTS there, not here']],
           lib_symbols] + items + [[Sym('sheet_instances'), [Sym('path'), '/', [Sym('page'), '1']]], [Sym('embedded_fonts'), Sym('no')]]
    open(os.path.join(HERE, PROJECT + '.kicad_sch'), 'w').write(dump(sch) + '\n')
    pro = os.path.join(HERE, PROJECT + '.kicad_pro')
    if not os.path.exists(pro):
        open(pro, 'w').write('{"meta": {"filename": "%s.kicad_pro", "version": 1}, "sheets": [["%s", ""]]}\n' % (PROJECT, ROOT))
    # BOM straight from PARTS (JLC format), DNP and placeholders excluded
    import csv, collections
    groups = collections.OrderedDict()
    for ref, lib, name, val, fp, lcsc, nets, dnp in PARTS:
        if dnp or not lcsc: continue
        groups.setdefault((val, fp, lcsc), []).append(ref)
    with open(os.path.join(HERE, 'lyra_ring_bom_jlc.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC'])
        for (val, fp, lcsc), refs in groups.items(): w.writerow([val, ','.join(refs), fp.split(':')[1], lcsc])
    nets = collections.Counter(n for p in PARTS for n in p[6].values() if n)
    print('parts %d (%d DNP), nets %d' % (len(PARTS), sum(p[7] for p in PARTS), len(nets)))
    single = [n for n, c in nets.items() if c == 1]
    print('single-pin nets (check):', single)

if __name__ == '__main__':
    build()
