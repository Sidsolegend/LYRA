// =====================================================================
//  LYRA glasses — temple module v1 (teleprompter, right arm)
//  Every dimension marked MEASURE is a guess until you measure your
//  glasses and run the bench jig (bench_jig.scad). Print the fit coupons
//  first (part = "clip_coupon", "head_*_print"), then the full module.
//
//  Frame (right arm, seen from outside): +X back along the arm toward the
//  ear, hinge at x = 0; +Y outward, the arm's outer face at y = 0; Z up,
//  arm centre at z = 0.
//
//  Light path (two reflections, so the image is NOT mirrored: MIRROR H 0):
//     OLED (faces forward) --a--> fold mirror (front-outer corner)
//       --b--> 12 mm lens --> combiner (in front of the glasses lens)
//       --> through the glasses lens into the pupil.
//     a + b = focus, the bench jig's scale reading.
//
//  Three printed parts:
//   * top + bottom: the housing, split on the optical axis. Holds the OLED,
//     fold mirror, battery, switch and XIAO, and snaps onto the temple arm.
//     Both halves print split face down with no supports; 4 x M2x10 close it.
//   * cage: two thin rails that cross in front of the glasses lens, carrying
//     the lens (in a ring) and the combiner (in a groove). Open between the
//     rails, and only the upper rail reaches the combiner, so nothing printed
//     sits at eye level in front of your pupil. Its tongues
//     slide in the housing: in/out is the focus adjustment (+/- slide mm).
//     The combiner's position and tilt come from your pupil position and
//     where you want the text (image_out / image_up).
//
//  vision = true builds the camera version instead (XIAO Sense, see BUILD.md): the XIAO moves
//  to the front under a small turret that holds the camera and its capture LED, a thicker
//  battery and the speaker amp go behind it, and part "ear_pod" carries the bone-conduction
//  transducer near your ear.
//
//  part = "all" | "top" | "bottom" | "cage"
//       | "top_print" | "bottom_print" | "cage_print"
//       | "head_top_print" | "head_bottom_print"   optics end only: fit + optical test
//       | "clip_coupon"                            10 mm of the arm channel: fit test
//       | "ear_pod" | "ear_pod_print"              vision: transducer holder for the arm
//       | "fc_parts" | "fc_frame" | "fc_beam" | "fc_pod"   fit checks: must render EMPTY (verify.py)
// =====================================================================

part = "all";
vision = false;           // true = camera version
c3 = false;               // true (with vision = true): the camera-version housing carrying an ESP32-C3 SuperMini,
                          // camera turret plugged, until the XIAO Sense arrives: then drop the shim and the plugs
round_speaker = false;    // true: the ear pod holds a 16 mm round speaker instead of the bone-conduction transducer

/* [Glasses: MEASURE] */
arm_t = 3.0;              // temple arm thickness (sideways)  [photo estimate, FC9883 52-17-144]
arm_h = 4.0;              // temple arm height  [ruler, 2026-12-09]
hinge_to_lens_front = 7;  // hinge axis to the lens front face at its outer edge, along the arm
front_clear = 5.5;        // how far the lens bulges / the rim sticks out in front of that, plus 1.5
end_out = 1.0;            // how far the hinge / end piece sticks out past the arm's outer face
clip_x0 = 3;              // arm channel starts this far behind the hinge (clear of the barrel)
pupil_in = 43;            // arm outer face to your pupil centre, sideways  [ruler, 2026-12-09]
pupil_down = 12.5;        // arm centre line down to your pupil centre  [ruler, 2026-12-09: 15 to top edge, 10 to bottom]
eye_relief = 14;          // lens front face to the pupil (lens thickness + vertex distance)

/* [Where the text appears] */
image_out = 10;           // degrees outward from straight ahead
image_up = 10;            // degrees upward

/* [Optics: from the bench jig] */
focus = 36.0;             // OLED glass to lens flat face (bench scale reading; f=40 lens)
lens_d = 10.0;  lens_edge_t = 1.7;  lens_fit = 0.2;  lens_lip = 1.0;   // 10 mm f=40 lens, 2.3 mm centre / 1.7 mm edge
board_w = 17.0;  board_h = 11.0;  oled_stack_t = 3.3;   // 0.42" module, measured: header pins on a short (Y) end
pin_room = 1.5;                                    // behind the board: its back parts (1.3) and the clipped pins' joints
act_w = 8.6;  act_h = 4.8;                         // lit area of the 0.42" panel
mirror_w = 14;  mirror_h = 10;  mirror_t = 1.6;    // fold mirror (1.6 mm acrylic mirror, cut to size)
comb_w = 15;  comb_h = 15;  comb_t = 1.1;          // combiner: 15 x 15 x 1.1 beamsplitter plate

/* [Electronics] */
xiao_l = 21.0;  xiao_w = 17.8;  xiao_t = 4.5;      // XIAO ESP32-S3, standing, USB-C down
batt_l = 30;  batt_h = 15;  batt_t = 4;            // 401530 LiPo, about 150 mAh
sw_l = 8.6;  sw_w = 3.7;  sw_h = 3.6;              // SS12D00 slide switch body: MEASURE yours
wire_gap = 1.5;                                    // beside the battery / under the XIAO

/* [Vision version only] */
c3_l = 23.5;  c3_w = 17.5;  c3_t = 4.0;            // ESP32-C3 SuperMini, standing, USB-C down: MEASURE yours (caliper, 2026-12-06)
spkr_d = 16.0;  spkr_t = 4.5;                      // SP10-16mm 1 W 8 ohm speaker: MEASURE yours
brd_l = (vision && c3) ? max(xiao_l, c3_l) : xiao_l;   // bay height covers whichever board is longer
sense_t = 10.5;                                    // XIAO Sense stack (XIAO + camera board), thickness
vbatt_l = 30;  vbatt_h = 20;  vbatt_t = 6;         // 602030 LiPo, about 300 mAh
amp_l = 18;  amp_h = 18.6;  amp_t = 3.4;           // MAX98357A board: the 18 mm edge with the 7 pin holes on top
cam_s = 8.6;  cam_d = 6.5;  cam_lens = 6.2;        // OV2640 head: square side, depth, lens barrel
led_d = 3.1;                                       // capture LED
trans_l = round_speaker ? spkr_d : 22;             // bone-conduction transducer (MEASURE yours), or the round speaker's bounding box
trans_h = round_speaker ? spkr_d : 14.5;
trans_t = round_speaker ? spkr_t : 8;
press = 2.5;                                       // how far its face stands in from the arm's inner face

/* [C3 build: what holds each part, room for wires and solder joints] */
c3_bar = 11;               // C3 spacer + shim width: the middle of the board only, both pad rows stay free (> the 9.6 USB slot)
amp_pcb = 1.6;  amp_comp = 1.8;                    // MAX98357A: board thickness, height of the parts on its front: MEASURE
amp_back = 1.2;            // behind the amp board (outer wall side): its header joints
amp_lift = 3.5;            // amp board above the floor: wires run under it (the guides' ledges sit above the floor channel)
amp_guides_on = true;      // false: no amp guides (if your amp board differs, hold it with foam tape instead)
amp_grip = 0.5;            // how far the guide ribs reach over the amp board's side edges (keep that strip free of parts)
conn_w = 5.9;  conn_t = 4.5;  conn_l = 13;         // battery plug pair, mated (JST-PH 2.0), standing: MEASURE yours
batt_stop = 3;             // floor rib behind the cell's far end (cell leads exit that end, above the rib)
lens_crush = 0.15;         // three crush ribs in the lens seat: the lens presses in and stays
cage_pinch = 0.25;         // bump on the cage's upper tongue: it pinches in its slot, so focus stays put (spares: 0.15 / 0.35)
sw_detent = 0.35;          // ridge on the switch wedge that the switch snaps past

/* [Shell] */
wall = 1.2;  fit = 0.2;  slot_fit = 0.3;  snap = 0.4;
rail_t = 2.0;  groove = 0.8;                       // cage rails; how deep the combiner sits in the upper one
mort = 5;  slide = 3.0;                            // rail tongue length in the housing; focus travel (+/- slide mm)
m2_clear = 2.3;  m2_pilot = 1.7;  m2_head = 4.0;  screw_grip = 4.0;

$fn = 64;
eps = 0.01;

function unit(v) = v / norm(v);

// ---- optics layout ---------------------------------------------------------
tube_w = board_w + 2 * fit;                    // OLED pocket, Y
tube_h = board_h + 2 * fit;                    // ... and Z
y_t = end_out + wall + tube_w / 2;             // OLED / tube axis (clear of the end piece)
y_out = y_t + tube_w / 2 + wall;               // housing outer face at the optics
seat_d = lens_d + lens_fit;
arm_r = seat_d / 2 + wall;                     // cage half-width (x)
x_f = -hinge_to_lens_front - front_clear - arm_r;   // fold mirror + cage centre line

pupil = [-hinge_to_lens_front + eye_relief, -pupil_in, -pupil_down];
D = pupil[0] - x_f;
comb = [x_f, pupil[1] + D * tan(image_out), pupil[2] + D * tan(image_up)];
z_ax = comb[2];                                // optical axis height = split plane

// combiner orientation: its normal bisects "in" (travelling -Y) and "out" (to the pupil)
o_dir = unit(pupil - comb);
n_c = unit(o_dir - [0, -1, 0]);
u_c = unit(cross([0, 0, 1], n_c));             // along the plate, horizontal (toward -X, +Y)
v_c = cross(n_c, u_c);                         // along the plate, up
hz = comb_h / 2 * v_c[2] + comb_t / 2 * abs(n_c[2]);                 // plate top edge above the axis
comb_xh = comb_w / 2 * abs(u_c[0]) + comb_t / 2 * abs(n_c[0]) + comb_h / 2 * abs(v_c[0]);
comb_yh = comb_w / 2 * abs(u_c[1]) + comb_t / 2 * abs(n_c[1]) + comb_h / 2 * abs(v_c[1]);
rail_z0 = hz - groove;                         // rails' inner faces, +/- from the axis

// The combiner slides into its grooves from the front edge (-X). The lens ring must stay
// clear of that path, and sits as close to the combiner as the focus allows: every mm
// nearer the eye widens the part of the screen you can see.
ring_t = lens_edge_t + wall;
y_ring_min = comb[1] + arm_r * abs(u_c[1] / u_c[0]) + comb_t + 1.0;   // ring's far (-Y) face
mir_half = mirror_w / (2 * sqrt(2));
tube_w2 = act_w / 2 + 0.9;                     // light channel half-width
tube_zh = act_h / 2 + 2.1;                     // light channel half-height
a_min = max(mir_half + 3, arm_r + fit + 1.0);  // OLED clear of the mirror and of the rail slots
b_max = y_t - (y_ring_min + ring_t);
b = min(focus - a_min, b_max);                 // fold centre to lens flat face (along -Y)
a = focus - b;                                 // OLED glass to fold centre (along -X)
y_lf = y_t - b;                                // lens flat face (faces the fold)
x_oled = x_f + a;
x_bb = x_oled + oled_stack_t + pin_room;       // back of the OLED pocket
opt_h = max(rail_z0 + rail_t + fit + wall, tube_h / 2 + wall);       // optics block half-height
hx0 = x_f - arm_r - fit - 1.4;                 // housing front face
y_far = comb[1] - comb_yh - 2.5;               // cage's far end
y_tongue = end_out + mort;

// ---- electronics layout ------------------------------------------------------
B_l = vision ? vbatt_l : batt_l;  B_h = vision ? vbatt_h : batt_h;  B_t = vision ? vbatt_t : batt_t;
X_t = vision ? sense_t : xiao_t - 1;           // what stands in the XIAO bay, above its solder room
bay_t = vision ? max(B_t + amp_t + 0.6, X_t, cam_s + 0.3 + led_d + 0.8 - wire_gap) + wire_gap
               : max(B_t, X_t) + wire_gap;
elec_in = max(brd_l, B_h) / 2 + fit;          // bay half-height
elec_h = elec_in + wall;
back_t = m2_head + 0.4 + 1.2;                  // wall behind the OLED (takes a screw)
post_t = m2_head + 0.4 + 1.6;                  // screw posts
yb0 = end_out + wall;                          // bays' inner wall
y_box = yb0 + bay_t + wall;                    // electronics outer face
// The switch sits above the battery when there is room, otherwise past its end.
sw_above = B_h + sw_h + 1.5 <= 2 * elec_in;
batt_bay = B_l + 2 * fit + (sw_above ? 0 : sw_l + 2.5);
xiao_bay = xiao_w + 2 * fit;
// Two bays, each followed by a screw post. Teleprompter: battery then XIAO. Vision: XIAO
// first, so its camera looks forward from the turret over the optics.
xA0 = x_bb + back_t;
xA1 = xA0 + (vision ? xiao_bay : batt_bay);
xB0 = xA1 + post_t;
xB1 = xB0 + (vision ? batt_bay : xiao_bay);
x_end = xB1 + post_t;
x_b0 = vision ? xB0 : xA0;  x_b1 = vision ? xB1 : xA1;     // battery bay
x_x0 = vision ? xA0 : xB0;  x_x1 = vision ? xA1 : xB1;     // XIAO bay
sw_x = x_b1 - sw_l / 2 - 1.0;                  // switch centre, top rear of the battery bay
turret_h = cam_s + 0.4 + wall;                 // vision: camera turret above the box
// Battery hatch (camera layout, where the switch is not above the battery): a slot in the roof
// over the battery lets it be unplugged and lifted straight out; the lid is a pressed-in plug.
c3m = vision && c3;
batt_hatch = c3m && !sw_above;
hatch_x0 = x_b0 + fit - 0.2;  hatch_x1 = x_b0 + fit + B_l + 0.2;
hatch_y0 = yb0;  hatch_y1 = c3m ? yb0 + bay_t - 1.0 : yb0 + B_t + 0.8;   // c3: also over the amp and the battery plug
lid_c = 0.1;                                   // lid clearance in the slot (two snap bumps hold it)
// c3 build: amp board standing against the outer wall in two guide slots, lifted off the floor
amp_x0 = x_b0 + fit;  amp_x1 = amp_x0 + amp_l;
amp_y1 = yb0 + bay_t - amp_back;  amp_y0 = amp_y1 - amp_pcb;
amp_z0 = z_ax - elec_in + amp_lift;
conn_x0 = amp_x1 + fit + 1.6;                  // battery plug pair, past the rear amp guide
conn_y0 = yb0 + bay_t - 0.5 - conn_t;
c3_x0 = x_x0 + fit;  c3_xm = c3_x0 + c3_w / 2;  c3_y0 = yb0 + wire_gap;

// ---- arm channel ---------------------------------------------------------------
arm_floor = -arm_h / 2 - fit - wall;
clip_top = arm_h / 2 + fit + wall;
clip_w = arm_t + fit + wall;

// [x, y]; all four go in from the top
screws = [[x_f - 5.5, y_t + 4.8], [x_bb + back_t / 2, y_t + 2.5],
          [xA1 + post_t / 2, yb0 + bay_t / 2], [xB1 + post_t / 2, yb0 + bay_t / 2]];

// ---- what you will see ------------------------------------------------------------
path_eye = (y_lf - lens_edge_t - comb[1]) + norm(pupil - comb);
fov_seen = 2 * atan((lens_d - 2 * lens_lip + 4) / 2 / path_eye);   // 4 mm pupil
fov_screen = 2 * atan(act_w / 2 / focus);

assert(a >= a_min - eps, "focus too short for this layout");
assert(y_lf <= end_out - slide - 1, "focus too short: the lens ring would sit inside the housing");
assert(comb_xh <= arm_r, "combiner wider than the cage: lower comb_w");
assert(rail_z0 - fit >= mirror_h / 2 + slot_fit + 0.8, "rail slots would cut into the mirror slot: cut the mirror shorter or use a taller combiner");
assert(rail_z0 - fit >= tube_zh + 1.2, "rail slots would cut into the light channel: use a taller combiner");
assert(z_ax - elec_h < arm_floor - clip_w + eps && z_ax + elec_in > arm_floor, "arm channel and housing do not overlap: check pupil_down / image_up");
echo(str("combiner ", round(comb[1] - pupil[1]), " mm outward and ", round(comb[2] - pupil[2]), " mm above your pupil, ", round(D), " mm in front"));
echo(str("a = ", a, ", b = ", b, "; lens -> eye path ", round(path_eye), " mm: about ", round(fov_seen), " deg of view vs ", round(fov_screen), " deg of screen"));
echo(str("housing ", round(x_end - hx0), " mm long, ", round(2 * elec_h + (vision ? turret_h : 0)), " mm tall, ", round(max(y_out, y_box) - end_out), " mm proud; cage reaches ", round(-y_far), " mm in from the arm"));

// =====================================================================
//  Housing
// =====================================================================
module housing_solid() {
  // optics block
  translate([hx0, end_out, z_ax - opt_h]) cube([x_bb + back_t - hx0, y_out - end_out, 2 * opt_h]);
  // electronics box
  translate([x_bb, end_out, z_ax - elec_h]) cube([x_end - x_bb, y_box - end_out, 2 * elec_h]);
  // vision: camera turret on top of the XIAO bay's front end
  if (vision) translate([x_x0 - wall, end_out, z_ax + elec_h - eps]) cube([cam_d + 0.5 + 2 * wall, y_box - end_out, turret_h]);
  // arm channel: outer wall up to the lips, floor, head-side wall, and a 45 deg chamfer
  // under the floor so it never prints in mid-air
  translate([clip_x0, 0, arm_floor - clip_w]) cube([x_end - clip_x0, yb0, clip_top - arm_floor + clip_w]);
  hull() {
    translate([clip_x0, -clip_w, arm_floor]) cube([x_end - clip_x0, clip_w + eps, clip_top - arm_floor]);
    translate([clip_x0, -eps, arm_floor - clip_w]) cube([x_end - clip_x0, eps * 2, clip_w]);
  }
}

module light_side()      // the half-space the light travels in (the other side of the mirror stays solid)
  translate([x_f, y_t, z_ax - 50]) rotate(45) translate([-100, -100, 0]) cube([200, 100, 100]);

module optics_cut() {
  // OLED pocket: the glass rests on the narrower light channel in front of it
  translate([x_oled - 0.2, y_t - tube_w / 2, z_ax - tube_h / 2]) cube([x_bb - x_oled + 0.2, tube_w, tube_h]);
  // light channel: OLED -> fold, fold -> out of the inner face
  intersection() {
    union() {
      translate([x_f - tube_w2 - 1, y_t - tube_w2, z_ax - tube_zh]) cube([x_oled - x_f + tube_w2 + 1, 2 * tube_w2, 2 * tube_zh]);
      translate([x_f - tube_w2, end_out - 1, z_ax - tube_zh]) cube([2 * tube_w2, y_t - end_out + 1, 2 * tube_zh]);
    }
    light_side();
  }
  // fold mirror slot
  translate([x_f, y_t, z_ax]) rotate(45) cube([mirror_w + 2 * slot_fit, mirror_t + slot_fit, mirror_h + 2 * slot_fit], center = true);
  // slots for the cage's rail tongues
  for (s = [-1, 1]) translate([x_f - arm_r - fit, end_out - 1, z_ax + s * (rail_z0 + rail_t / 2) - rail_t / 2 - fit / 2])
    cube([2 * (arm_r + fit), mort + slide + 1.5, rail_t + fit]);
  // OLED header joints: a recess in the back wall at both short ends of the board (either way round)
  for (s = [-1, 1]) translate([x_bb - 0.1, y_t + s * (board_w / 2 - 1.4) - 1.4, z_ax - tube_h / 2]) cube([1.3, 2.8, tube_h]);
  // OLED wires: through the back wall into the battery bay
  translate([x_bb - 0.1, y_t - tube_w / 2, z_ax - 3.5]) cube([back_t + 0.2, min(5, yb0 + bay_t - (y_t - tube_w / 2)), 7]);
}

module elec_cut() {
  // battery bay (the battery sits at the bottom; switch and solder joints go above it)
  translate([x_b0, yb0, z_ax - elec_in]) cube([x_b1 - x_b0, bay_t, 2 * elec_in]);
  // XIAO bay, USB-C through the floor
  translate([x_x0, yb0, z_ax - elec_in]) cube([x_x1 - x_x0, bay_t, 2 * elec_in]);
  translate([(x_x0 + x_x1) / 2 - 4.8, yb0, z_ax - elec_h - 1]) cube([9.6, bay_t, wall + 1.1]);
  // wires between the bays: along the floor, under the screw post
  translate([xA1 - 0.1, yb0, z_ax - elec_in]) cube([post_t + 0.2, bay_t, 2.5]);
  // switch lever through the roof
  translate([sw_x - 2.6, yb0 + (sw_w + fit) / 2 - 1.2, z_ax + elec_in - 0.1]) cube([5.2, 2.4, wall + 1]);
  // antenna lead out of the top of the XIAO bay (the antenna sticks on the outer face)
  translate([(x_x0 + x_x1) / 2 - 1.5, yb0 + bay_t - 0.1, z_ax + elec_in - 3]) cube([3, wall + 1, 2.5]);
  if (batt_hatch) translate([hatch_x0, hatch_y0, z_ax + elec_in - 0.5]) cube([hatch_x1 - hatch_x0, hatch_y1 - hatch_y0, wall + 1.5]);
  if (vision) {
    // turret: open below into the XIAO bay (the camera's flex comes straight up), lens and
    // capture LED through its front wall
    translate([x_x0, yb0, z_ax + elec_in - 0.1]) cube([cam_d + 0.5, bay_t, wall + cam_s + 0.5]);
    // (the holes stay when c3 = true: the lens_plug and led_plug parts close them until the Sense is fitted)
    translate([x_x0 - wall - 1, cam_y, cam_z]) rotate([0, 90, 0]) cylinder(d = cam_lens, h = wall + 2);
    translate([x_x0 - wall - 1, led_y, cam_z]) rotate([0, 90, 0]) cylinder(d = led_d, h = wall + 2);
    // transducer wires out of the back, in the split face
    translate([x_b1 - 0.1, yb0, z_ax]) cube([post_t + 0.2, 2.2, 1.6]);
  }
}
cam_y = yb0 + cam_s / 2 + 0.15;                // camera centre
cam_z = z_ax + elec_h + (cam_s + 0.4) / 2;
led_y = yb0 + cam_s + 0.3 + 0.8 + (bay_t - cam_s - 1.1) / 2;
// vision: a thin rib keeps the camera head beside the LED (bridges front wall to back wall)
module turret_rib() translate([x_x0 - eps, yb0 + cam_s + 0.3, z_ax + elec_h]) cube([cam_d + 0.5 + 2 * eps, 0.8, cam_s + 0.4 + eps]);

// keeps the switch against the inner wall: a 45 deg wedge off the outer wall (prints without support)
module switch_wedge() {
  w = bay_t - sw_w - fit;
  translate([sw_x - sw_l / 2 - 1.5, yb0 + bay_t + eps, z_ax + elec_in + eps]) rotate([90, 0, 90])
    linear_extrude(x_b1 - (sw_x - sw_l / 2 - 1.5) + eps) polygon([[0, 0], [-w, 0], [-w, -sw_h], [0, -sw_h - w]]);
}

module clip_cut() {
  // open-topped channel; two lips at the top hold the arm down
  difference() {
    translate([clip_x0 - 1, -arm_t - fit, -arm_h / 2 - fit]) cube([x_end - clip_x0 + 2, arm_t + fit + eps, 50]);
    for (y = [-arm_t - fit - eps, -snap]) translate([clip_x0 - 2, y, arm_h / 2 + fit]) cube([x_end - clip_x0 + 4, snap + 2 * eps, wall]);
  }
}

module housing() {
  difference() {
    housing_solid();
    optics_cut(); elec_cut(); clip_cut();
  }
  intersection() { switch_wedge(); translate([x_b0, yb0, z_ax + eps]) cube([x_b1 - x_b0, bay_t, elec_in]); }   // top half only
  if (vision) turret_rib();
  if (c3m) { if (amp_guides_on) amp_guides(); batt_stop_rib(); }
  oled_back_ribs();
  if (!sw_above) switch_ledges();
}

// when the switch sits past the battery (nothing under it): a ridge along the wedge's face, just under the switch.
// Push the switch up into the top half past it (sloped lead-in) and it clicks over; its flat top stops it dropping.
module switch_ledges() {
  zs = z_ax + elec_in - sw_h;                   // switch bottom
  yf = yb0 + sw_w + fit;                         // wedge face
  translate([sw_x - sw_l / 2, 0, 0]) hull() {
    translate([0, yf - sw_detent, zs - 0.05]) cube([sw_l, sw_detent + eps, 0.05]);
    translate([0, yf, zs - 1.25]) cube([sw_l, 1.25, 0.05]);      // into the wedge's 45 deg underside
  }
}

// two ribs behind the OLED board's long edges (clear of the header pins at the short ends) stop it sliding back
// into the pin room: the focus stays where you set it
module oled_back_ribs() for (s = [-1, 1])
  translate([x_oled + oled_stack_t + 0.05, y_t - (board_w / 2 - 3.2), s > 0 ? z_ax + tube_h / 2 - 1.0 : z_ax - tube_h / 2 - eps])
    cube([x_bb - x_oled - oled_stack_t - 0.05 + eps, board_w - 6.4, 1.0 + eps]);

// c3 build: the amp board's two side edges stand in slots, on a 1 mm ledge (floor wires pass under the guides),
// and the top half's ledge stops it lifting. Drop it into the bottom half, then close.
module amp_guides() for (e = [0, 1]) {
  gx0 = e == 0 ? x_b0 - 0.3 : amp_x1 - amp_grip;    // front guide: into the post, above the floor wire channel
  gx1 = e == 0 ? amp_x0 + amp_grip : amp_x1 + fit + 1.0;
  gy0 = amp_y0 - fit / 2 - 1.0;
  gz0 = amp_z0 - 1.0;
  difference() {
    translate([gx0, gy0, gz0]) cube([gx1 - gx0, yb0 + bay_t - gy0 + eps, z_ax + elec_in - 0.05 - gz0]);   // on the outer wall, just under the roof (the lid sits there)
    translate([e == 0 ? gx0 - 1 : gx0 - 1, amp_y0 - fit / 2, amp_z0]) cube([e == 0 ? gx1 - gx0 + 2 : amp_x1 + fit - gx0 + 1, amp_pcb + fit, amp_h + fit]);
  }
}
// c3 build: stops the cell sliding back. 45 deg on its free side, so it prints in the flipped bottom half.
module batt_stop_rib() {
  bx = x_b0 + fit + B_l + 0.3;
  hull() {
    translate([bx, yb0 - eps, z_ax - elec_in - eps]) cube([1.2, B_t, batt_stop]);
    translate([bx, yb0 - eps, z_ax - elec_in - eps]) cube([1.2, eps, batt_stop + B_t]);
  }
}

module screw_holes(top) for (s = screws) translate([s[0], s[1], z_ax])
  if (top) {
    translate([0, 0, -1]) cylinder(d = m2_clear, h = 100);
    translate([0, 0, screw_grip]) cylinder(d = m2_head + 0.4, h = 100);   // deep counterbore: one screw length fits all
  } else translate([0, 0, -6.5]) cylinder(d = m2_pilot, h = 7.5);

module top() difference() {
  intersection() { housing(); translate([-200, -200, z_ax]) cube([400, 400, 100]); }
  screw_holes(true);
}
module bottom() difference() {
  intersection() { housing(); translate([-200, -200, z_ax - 100]) cube([400, 400, 100]); }
  screw_holes(false);
}

// =====================================================================
//  Cage
// =====================================================================
module comb_glass(grow = 0, sweep = 0) hull() for (t = [0, sweep])
  multmatrix([[u_c[0], n_c[0], v_c[0], comb[0] + t * u_c[0]], [u_c[1], n_c[1], v_c[1], comb[1] + t * u_c[1]],
              [u_c[2], n_c[2], v_c[2], comb[2] + t * u_c[2]], [0, 0, 0, 1]])
    cube([comb_w + 2 * grow, comb_t + 2 * grow, comb_h + 2 * grow], center = true);

// The lower rail stops at the lens ring: past it, only the upper rail (stiffened by a rib on
// its back edge) carries on to the combiner, so nothing printed sits at or below eye level
// in front of the pupil. The combiner hangs in the upper groove: hold it with a small piece of tape (nothing is glued, so it can come out).
rib_t = 1.6;  rib_h = 4;
module cage() difference() {
  union() {
    translate([x_f - arm_r, y_far, z_ax + rail_z0]) cube([2 * arm_r, y_tongue - y_far, rail_t]);
    translate([x_f - arm_r, y_lf - ring_t, z_ax - rail_z0 - rail_t]) cube([2 * arm_r, y_tongue - y_lf + ring_t, rail_t]);
    translate([x_f + arm_r - rib_t, y_far, z_ax + rail_z0 + rail_t - eps]) cube([rib_t, end_out - slide - 0.5 - y_far, rib_h]);
    translate([x_f - arm_r, y_lf - ring_t, z_ax - rail_z0 - eps]) cube([2 * arm_r, ring_t, 2 * rail_z0 + 2 * eps]);
  }
  // lens seat (flat face toward the fold) and its aperture
  translate([x_f, y_lf + 1, z_ax]) rotate([90, 0, 0]) cylinder(d = seat_d, h = 1 + lens_edge_t);
  translate([x_f, y_lf, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d - 2 * lens_lip, h = ring_t + 1);
  // combiner groove, open at the front edge so the glass slides in
  comb_glass(slot_fit / 2, 40);
}
// (the crush ribs are added back inside the seat, see cage_all)
module lens_ribs() intersection() {
  for (a = [90, 210, 330]) translate([x_f + (lens_d / 2 - lens_crush + 0.3) * cos(a), y_lf + 1, z_ax + (lens_d / 2 - lens_crush + 0.3) * sin(a)])
    rotate([90, 0, 0]) cylinder(d = 0.6, h = 1 + lens_edge_t, $fn = 16);
  translate([x_f, y_lf + 1, z_ax]) rotate([90, 0, 0]) cylinder(d = seat_d + eps, h = 1 + lens_edge_t);
}
// focus lock: a low bump across the upper tongue's top, inside the slot at any focus setting. It pinches the tongue
// (cage_pinch - fit of interference), so the cage stays where you push it. Print spares with other cage_pinch values.
module cage_bump() translate([x_f - arm_r + 1, y_tongue - 2.0, z_ax + rail_z0 + rail_t - eps]) cube([2 * arm_r - 2, 1.5, cage_pinch + eps]);
module cage_all() { cage(); lens_ribs(); cage_bump(); }

// =====================================================================
//  Ghosts (bought parts, your glasses, the light), assembly, fit checks
// =====================================================================
module g_oled() translate([x_oled, y_t - board_w / 2, z_ax - board_h / 2]) cube([oled_stack_t, board_w, board_h]);
module g_lens() translate([x_f, y_lf, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d - 2 * lens_crush - 0.05, h = lens_edge_t);   // the crush ribs are meant to touch
module g_mirror() translate([x_f, y_t, z_ax]) rotate(45) cube([mirror_w, mirror_t, mirror_h], center = true);
module g_batt() translate([x_b0 + fit, yb0, z_ax - elec_in]) cube([B_l, B_t, B_h]);
module g_xiao() translate([x_x0 + fit, yb0 + wire_gap, z_ax - xiao_l / 2]) cube([xiao_w, X_t, xiao_l]);
// the hatch lid: a plug that fills the roof slot flush, with a small pull tab on top
// Modelled where it sits. A plug fills the roof slot, a 0.6 mm flange rests on the roof (wider at the back end: lift it
// there with a nail), a block presses the cell down and a plate holds it against the inner wall. Two wedge bumps under
// the roof's edge snap it in.
module batt_lid() {
  rz = z_ax + elec_in;                           // roof's inner face
  translate([hatch_x0 + lid_c, hatch_y0 + lid_c, rz]) cube([hatch_x1 - hatch_x0 - 2 * lid_c, hatch_y1 - hatch_y0 - 2 * lid_c, wall]);
  translate([hatch_x0 - 1, hatch_y0 + lid_c, rz + wall]) cube([hatch_x1 - hatch_x0 + 3.5, hatch_y1 - hatch_y0 + 1 - lid_c, 0.6]);   // not past the inner wall: the arm channel's wall stands higher there
  bz = z_ax - elec_in + B_h + 0.1;               // just above the cell
  translate([x_b0 + fit + 2, yb0 + 1, bz]) cube([B_l - 4, B_t - 2, rz - bz + eps]);
  translate([x_b0 + fit + 2, yb0 + B_t + 0.2, bz - 12]) cube([amp_x1 - 1 - (x_b0 + fit + 2), 1.0, rz - bz + 12 + eps]);
  for (x = [hatch_x0 + 6, hatch_x1 - 8]) hull() {                 // tab hanging from the plug, catch on its outer edge
    translate([x, hatch_y1 - lid_c - 1.0, rz - 0.8]) cube([5, 1.0, 0.8]);
    translate([x, hatch_y1 - lid_c - 1.0, rz - 0.05]) cube([5, 1.0 + 0.25 + lid_c, 0.05]);
  }
}
module g_c3() translate([x_x0 + fit, yb0 + wire_gap, z_ax - c3_l / 2]) cube([c3_w, c3_t, c3_l]);
module g_amp() if (c3m) {                       // board in its slots + its parts (clear of the gripped edge strips)
  translate([amp_x0, amp_y0, amp_z0]) cube([amp_l, amp_pcb, amp_h]);
  translate([amp_x0 + amp_grip + 0.1, amp_y0 - amp_comp, amp_z0]) cube([amp_l - 2 * amp_grip - 0.2, amp_comp + eps, amp_h]);
} else translate([x_b0 + fit, yb0 + bay_t - amp_t, z_ax - elec_in]) cube([amp_l, amp_t, amp_h]);
module g_cam() translate([x_x0, cam_y - (cam_s - 0.2) / 2, cam_z - (cam_s - 0.2) / 2]) cube([cam_d, cam_s - 0.2, cam_s - 0.2]);
module g_switch() translate([sw_x - sw_l / 2, yb0, z_ax + elec_in - sw_h]) cube([sw_l, sw_w, sw_h]);
module g_arm() translate([clip_x0 - 3, -arm_t, -arm_h / 2]) cube([x_end + 40, arm_t, arm_h]);
module g_frame() {       // end piece + the glasses lens with its bulge
  translate([-hinge_to_lens_front, -arm_t - 2, -arm_h / 2 - 2]) cube([hinge_to_lens_front + clip_x0 - 3, arm_t + 2 + end_out, arm_h + 4]);
  translate([-hinge_to_lens_front - front_clear + 1.5, -70, -45]) cube([front_clear + 0.5, 70 + end_out, 55]);
}
// the light, slightly inside the true cone so that touching surfaces do not count
module g_beam() {
  hull() {                                          // OLED -> fold
    translate([x_oled - 0.3, y_t - act_w / 2, z_ax - act_h / 2]) cube([0.1, act_w, act_h]);
    translate([x_f + tube_w2 - 0.7, y_t - tube_w2 + 0.3, z_ax - tube_zh + 0.5]) cube([0.1, 2 * tube_w2 - 0.6, 2 * tube_zh - 1]);
  }
  hull() {                                          // fold -> lens
    translate([x_f - tube_w2 + 0.3, y_t - tube_w2 + 0.6, z_ax - tube_zh + 0.5]) cube([2 * tube_w2 - 0.6, 0.1, 2 * tube_zh - 1]);
    translate([x_f, y_lf + 0.2, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d - 2 * lens_lip - 0.3, h = 0.1);
  }
  translate([x_f, y_lf - lens_edge_t - 0.1, z_ax]) rotate([90, 0, 0])                      // lens -> combiner
    cylinder(d = lens_d - 2 * lens_lip - 0.3, h = y_lf - lens_edge_t - comb[1] - comb_yh);
  hull() { translate(comb + 4 * o_dir) sphere(d = 4); translate(pupil) sphere(d = 4); }    // combiner -> pupil
}

// =====================================================================
//  Ear pod (vision): clips onto the arm near your ear and holds the transducer under the
//  arm, its face `press` mm in from the arm's inner face so it rests on the bone there.
//  One profile along its whole length, so it prints standing on an end with no supports.
// =====================================================================
pod_l = trans_l + 0.4 + 2 * wall;
pod_yb = trans_t - arm_t - press;              // transducer's back face
pod_z0 = arm_floor - trans_h - 0.4;            // its bottom edge
cup_d = round_speaker ? trans_t + 0.2 + 0.8 : 5;   // cup depth: round speaker + its snap lip
module ear_pod() difference() {
  union() {
    translate([0, 0, arm_floor]) cube([pod_l, wall, clip_top - arm_floor]);                      // outer wall
    translate([0, -clip_w, arm_floor]) cube([pod_l, clip_w + max(pod_yb, 0) + wall, wall]);      // floor = cup roof
    translate([0, -clip_w, arm_floor]) cube([pod_l, wall, clip_top - arm_floor]);                // head-side wall
    translate([0, pod_yb, pod_z0 - wall]) cube([pod_l, wall, arm_floor - pod_z0 + wall + eps]);  // cup back
    translate([0, pod_yb - cup_d, pod_z0 - wall]) cube([pod_l, cup_d + wall, wall]);             // cup bottom
    for (x = [0, pod_l - wall]) translate([x, pod_yb - cup_d, pod_z0 - wall]) cube([wall, cup_d + wall, arm_floor - pod_z0 + wall + eps]);
    for (y = [-arm_t - fit - eps, -snap]) translate([0, y, arm_h / 2 + fit]) cube([pod_l, snap + 2 * eps, wall]);   // lips
    // round speaker: it snaps in past a 0.6 mm lip on the cup bottom's front edge (the bottom flexes)
    if (round_speaker) translate([wall, pod_yb - cup_d, pod_z0 - wall]) cube([pod_l - 2 * wall, 0.8, wall + 0.6]);
  }
  translate([pod_l / 2, pod_yb - 1, (pod_z0 + arm_floor) / 2]) rotate([-90, 0, 0]) cylinder(d = 2.6, h = wall + 2);  // wires
}
module g_trans() translate([wall + 0.2, pod_yb - trans_t, pod_z0 + 0.2]) cube([trans_l, trans_t, trans_h]);

// c3 mode: a plate that fills the Sense's thickness behind the C3 so it cannot rattle. Remove it
// when the Sense goes in. Presses the C3 against the bay's inner wall.
// c3 mode, both modelled where they sit and both loose: the spacer behind the C3 (between its two pad rows, so the
// back joints and wires keep wire_gap of room beside it) and the shim in front (on the USB-C shell, clear of the
// buttons, with both pad rows free). Together they fill the bay to 0.15 mm. Remove both when the Sense goes in.
module c3_spacer() translate([c3_xm - c3_bar / 2, yb0 + 0.05, z_ax - elec_in]) cube([c3_bar, wire_gap - 0.1, c3_l - 2]);
module c3_shim() translate([c3_xm - c3_bar / 2, c3_y0 + c3_t + 0.05, z_ax - elec_in]) cube([c3_bar, bay_t - wire_gap - c3_t - 0.15, c3_l - 2]);
// c3 mode: close the camera and LED holes in the turret. A press-fit shank and a 0.6 mm head outside; prise it out
// for the Sense.
module plug(d) { cylinder(d = d + 1.6, h = 0.6); translate([0, 0, 0.6 - eps]) cylinder(d = d - 0.05, h = wall); }
module lens_plug() plug(cam_lens);
module led_plug() plug(led_d);
module loose() if (c3m) { c3_spacer(); c3_shim(); if (batt_hatch) batt_lid(); }
// keep-outs: solder joints and wire runs. Printed plastic and the loose parts must stay out of all of them.
module g_joints() {
  for (s = [-1, 1]) translate([x_oled + oled_stack_t, y_t + s * (board_w / 2 - 1.4) - 1.2, z_ax - board_h / 2]) cube([pin_room + 1.1, 2.4, board_h]);
  if (!sw_above) translate([sw_x - 3, yb0 + 0.5, z_ax + elec_in - sw_h - 2.5]) cube([6, sw_w - 1.0, 2.5]);   // switch pins + joints (on its centre line)
  if (c3m) {
    for (x = [c3_x0, c3_x0 + c3_w - 2.6]) translate([x, yb0 + eps, z_ax - elec_in]) cube([2.6, wire_gap, c3_l]);  // C3 back pad rows
    translate([amp_x0 + amp_grip + 0.1, amp_y1, amp_z0]) cube([amp_l - 2 * amp_grip - 0.2, amp_back - 0.05, amp_h]);   // amp back joints
    translate([conn_x0, conn_y0, z_ax - elec_in + 1.5]) cube([conn_w, conn_t, conn_l]);                                // battery plug pair
    // wire runs: OLED -> C3 bay, along the floor under the amp to the switch end, amp top -> speaker exit
    translate([x_bb - 0.5, y_t - tube_w / 2 + 1.8, z_ax - 1]) cube([x_x0 - x_bb + 1, 1.2, 2]);   // between the OLED's back ribs
    translate([xA1 - 0.5, amp_y0 - amp_comp + 0.1, z_ax - elec_in + 0.05]) cube([x_b1 - xA1, amp_y1 - amp_y0 + amp_comp + amp_back - 0.4, 1.4]);
    // speaker wires: over the amp, down beside the plug pair, round the cell's far end under the switch, out the back
    sx = x_b0 + fit + B_l - 3;  sy = yb0 + B_t + 0.3;  ex = x_b0 + fit + B_l + 1.6;
    translate([amp_x0 + 2, amp_y0 - fit / 2 - 2.0, amp_z0 + amp_h + 0.4]) cube([sx + 1 - amp_x0 - 2, 0.9, 1.2]);
    translate([sx, sy, z_ax + 0.2]) cube([1, amp_y0 - fit / 2 - 1.1 - sy, amp_z0 + amp_h + 1.6 - z_ax - 0.2]);
    translate([sx, sy, z_ax + 0.2]) cube([ex + 1 - sx, 1, 1.2]);
    translate([ex, yb0 + 0.4, z_ax + 0.2]) cube([1, sy + 1 - yb0 - 0.4, 1.2]);
    translate([ex, yb0 + 0.4, z_ax + 0.2]) cube([x_b1 + 0.3 - ex, 1.2, 1.2]);
  }
}

module assembly() {
  color("#2f7d5b") bottom();
  color("#3d9a72", 0.8) top();
  color("#c9a227") cage_all();
  color("#a05030") loose();
  %g_arm(); %g_frame(); %g_oled(); %g_lens(); %g_mirror(); %comb_glass(); %g_batt(); %g_xiao(); %g_switch();
  if (vision && c3) %g_c3();
  if (vision) { %g_amp(); %g_cam(); color("#4d4fa8") translate([x_end + 25, 0, 0]) ear_pod(); }
  %translate(pupil) sphere(2);
  %hull() { translate([x_oled, y_t, z_ax]) sphere(0.4); translate([x_f, y_t, z_ax]) sphere(0.4); }
  %hull() { translate([x_f, y_t, z_ax]) sphere(0.4); translate(comb) sphere(0.4); }
  %hull() { translate(comb) sphere(0.4); translate(pupil) sphere(0.4); }
}

module printed() { housing(); cage_all(); loose(); }
module head_cut() translate([-200, -200, -200]) cube([200 + x_bb + back_t, 400, 400]);
module flip() rotate([180, 0, 0]) children();

if (part == "all") assembly();
else if (part == "top") top();
else if (part == "bottom") bottom();
else if (part == "cage") cage_all();
else if (part == "top_print") translate([0, 0, -z_ax]) top();                        // split face down
else if (part == "bottom_print") flip() translate([0, 0, -z_ax]) bottom();
else if (part == "cage_print") translate([0, 0, x_f + arm_r]) rotate([0, 90, 0]) cage_all();   // rails on edge, groove mouths up
else if (part == "head_top_print") translate([0, 0, -z_ax]) intersection() { top(); head_cut(); }
else if (part == "head_bottom_print") flip() translate([0, 0, -z_ax]) intersection() { bottom(); head_cut(); }
else if (part == "clip_coupon") translate([0, 0, -z_ax]) intersection() {
  top(); translate([x_b0 + 8, -50, -100]) cube([10, 50 + yb0, 200]);
}
else if (part == "ear_pod") ear_pod();
else if (part == "ear_pod_print") rotate([0, -90, 0]) ear_pod();                           // standing on an end
else if (part == "fc_pod") intersection() { ear_pod(); union() { g_trans(); translate([-5, -arm_t, -arm_h / 2]) cube([pod_l + 10, arm_t, arm_h]); } }
else if (part == "fc_parts") intersection() {
  printed();
  union() { g_oled(); g_lens(); g_mirror(); comb_glass(); g_batt(); g_switch(); g_joints();
           if (!c3m) g_xiao(); if (vision) { g_amp(); g_cam(); if (c3) g_c3(); } }
}
else if (part == "fc_loose") intersection() { union() { housing(); cage_all(); } loose(); }
else if (part == "c3_shim") translate([-(c3_xm - c3_bar / 2), -(c3_y0 + c3_t + 0.05), -(z_ax - elec_in)]) c3_shim();       // flat as modelled
else if (part == "c3_spacer") translate([-(c3_xm - c3_bar / 2), -(yb0 + 0.05), -(z_ax - elec_in)]) c3_spacer();
else if (part == "batt_lid") translate([0, 0, z_ax + elec_in + wall + 0.6]) flip() batt_lid();                           // flange on the bed
else if (part == "lens_plug") lens_plug();
else if (part == "led_plug") led_plug();
else if (part == "g_joints") g_joints();
// assembled-pose pieces for b3d_check.py
else if (part == "g_oled") g_oled();
else if (part == "g_mirror") g_mirror();
else if (part == "g_lens") g_lens();
else if (part == "g_comb") comb_glass();
else if (part == "g_c3") g_c3();
else if (part == "g_batt") g_batt();
else if (part == "g_amp") g_amp();
else if (part == "g_switch") g_switch();
else if (part == "at_spacer") c3_spacer();
else if (part == "at_shim") c3_shim();
else if (part == "at_lid") batt_lid();
else if (part == "fc_frame") intersection() { printed(); union() { g_arm(); g_frame(); } }
else if (part == "fc_beam") intersection() { printed(); g_beam(); }
