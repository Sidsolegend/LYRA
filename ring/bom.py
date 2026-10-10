# LYRA ring v1 BOM (ESP32-C3 budget build). Prices/stock: live JLCPCB parts API, 2026-10-09.
# lib: BASIC = no fee, PREF = preferred extended (fee normally waived on Economic), EXT = ~$3 setup fee each
import csv
B=[ # ref, function, value/part, LCSC, lib, qty/board, unit $
 ('U1','MCU + BLE','ESP32-C3FH4 QFN-32 5x5','C2858491','EXT',1,2.1654),
 ('U2','IMU (gestures, tap, wake)','LSM6DS3TR-C LGA-14','C967633','EXT',1,1.5152),
 ('U3,U4','touch L / R','TTP223-BA6-TD SOT-23-6','C42422127','EXT',2,0.1916),
 ('U5','LiPo charger 15-30 mA','TP4054-42-SOT25R','C32574','PREF',1,0.1312),
 ('U6','3.3 V LDO, 1 uA Iq, 200 mA','XC6206P332MR-G SOT-23','C5446','BASIC',1,0.1426),
 ('Y1','40 MHz crystal +-10 ppm','7U40000E15UCG 3225','C252256','EXT',1,0.0979),
 ('AE1','2.4 GHz chip antenna','RFANT3216120A5T 1206','C127629','EXT',1,0.1171),
 ('Q1','motor driver','AO3400A SOT-23','C20917','BASIC',1,0.0888),
 ('D1','motor flyback','1N4148WS SOD-323','C2128','BASIC',1,0.0158),
 ('D2','charge-input reverse polarity','B5819W SOD-123','C8598','BASIC',1,0.0280),
 ('LED1','emblem glow','KT-0805G green 525 nm','C2297','BASIC',1,0.0163),
 ('C bulk','BLE burst reservoir','22 uF 0805','C45783','BASIC',3,0.2202),
 ('C','decoupling','10 uF 0603','C19702','BASIC',3,0.0304),
 ('C','decoupling / EN RC / TTP223','1 uF 0402','C52923','BASIC',4,0.0107),
 ('C','decoupling','100 nF 0402','C1525','BASIC',8,0.0045),
 ('C','crystal load (check vs CL at schematic)','15 pF 0402 C0G','C1548','BASIC',2,0.0038),
 ('R','EN / GPIO8 / GPIO9 / gate pulldown pull-ups','10k 0402','C25744','BASIC',5,0.0034),
 ('R','I2C pull-ups','4.7k 0402','C25900','BASIC',2,0.0027),
 ('R','charger PROG (~20 mA)','~51k 0402 (TBD at schematic)','C25741*','BASIC',1,0.0024),
 ('R','battery sense divider','1M 0402','C26083','BASIC',2,0.0026),
 ('R','LED / gate series','100R 0402','C25076','BASIC',2,0.0012),
 ('L/C','RF match (Espressif ref values, TBD)','0402 pF caps BASIC + 1 nH-range inductor','TBD','EXT?',3,0.02),
 ('J1','battery socket <= 2.0 mm','USER is choosing','-','EXT?',1,0.10),
]
fee=lambda l: 3.0 if l.startswith('EXT') else 0.0
with open('lyra_bom.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['ref','function','part','LCSC','lib','qty_per_board','unit_usd','line_usd_2_boards'])
    for r in B: w.writerow(list(r)+[round(r[5]*r[6]*2,3)])
parts2=sum(r[5]*r[6]*2 for r in B)
moq_pad=sum(max(0,20-2*r[5])*r[6] for r in B if r[4]=='BASIC' and r[6]<0.05)   # passives sold in 20s
ext=[r for r in B if r[4].startswith('EXT')]
print('parts for 2 boards: $%.2f (+~$%.2f min-order padding on cheap passives)'%(parts2,moq_pad))
print('extended parts (fee each ~$3): %d -> $%d   [%s]'%(len(ext),3*len(ext),', '.join(r[2].split()[0] for r in ext)))
