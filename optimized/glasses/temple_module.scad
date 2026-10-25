// =====================================================================
//  LYRA glasses — temple module v0 (teleprompter, right arm)
//  DRAFT: every dimension marked MEASURE is a guess until you measure
//  your glasses and run the bench jig (bench_jig.scad). Print it to check
//  fit and the light path, not to wear yet.
//
//  Frame (right arm, seen from outside): +X back along the arm toward the
//  ear, hinge at x = 0; +Y outward, the arm's outer face at y = 0; Z up,
//  arm centre at z = 0.
//
//  Light path (two reflections, so the image is NOT mirrored: MIRROR H 0):
//     OLED (faces forward) --a--> fold mirror (front-outer corner)
//       --b--> 12 mm lens --> combiner (in front of the glasses lens)
//       --> through the glasses lens into the pupil.
//     a + b = focus, the bench jig's reading. The lens sits right after the
//     fold so the lens-to-eye path stays short: it sets how much of the
//     screen you can see (echoed when you render).
//
//  The combiner is placed and tilted from your pupil position so the text
//  appears image_out deg outward and image_up deg upward from straight
//  ahead. It is held by two flat slabs (part "comb_print") that plug into
//  slots in the arm end: they print flat, and you can reprint them for
//  another angle without reprinting the module.
//
//  Split along the optical axis; both halves print split face down, no
//  supports, and close with three M2 screws. The temple arm drops into an
//  open-topped channel and snaps under two 0.4 mm lips.
//
//  part = "all" | "top" | "bottom" | "top_print" | "bottom_print"
//       | "comb_top" | "comb_bottom" | "comb_print"
// =====================================================================

part = "all";

/* [Glasses: MEASURE] */
arm_t = 4.0;              // temple arm thickness (sideways)
arm_h = 8.0;              // temple arm height
hinge_to_lens_front = 10; // hinge axis to the front face of the lens, along the arm
end_out = 1.0;            // how far the hinge / end piece sticks out past the arm's outer face
clip_x0 = 3;              // arm channel starts this far behind the hinge (clear of the barrel)
pupil_in = 38;            // arm outer face to your pupil centre, sideways
pupil_down = 12;          // arm centre line down to your pupil centre
eye_relief = 14;          // lens front face to the pupil (lens thickness + vertex distance)

/* [Where the text appears] */
image_out = 10;           // degrees outward from straight ahead
image_up = 10;            // degrees upward

/* [Optics: from the bench jig] */
focus = 23.0;             // OLED glass to lens flat face (bench scale reading)
lens_d = 12.0;  lens_edge_t = 2.0;  lens_fit = 0.2;  lens_lip = 1.0;
board_w = 12.0;  board_h = 11.0;  oled_stack_t = 2.2;   // 0.42" module
mirror_w = 14;  mirror_h = 12;  mirror_t = 1.1;   // first-surface fold mirror, cut to size
comb_w = 18;  comb_h = 12;  comb_t = 1.1;         // combiner (beamsplitter or cover slip)

/* [Electronics] */
xiao_l = 21.0;  xiao_w = 17.8;  xiao_t = 4.5;     // XIAO ESP32-S3, USB-C facing back
batt_l = 30;  batt_h = 15;  batt_t = 4;           // e.g. 401530 LiPo, about 150 mAh
wire_gap = 1.5;                                   // beside the battery, for the OLED wires

/* [Shell] */
wall = 1.2;  fit = 0.2;  slot_fit = 0.3;  snap = 0.4;
slab_t = 1.8;                                      // combiner holder slabs
m2_clear = 2.3;  m2_pilot = 1.7;  m2_head = 4.0;  cbore = 2.0;

$fn = 64;
eps = 0.01;

function unit(v) = v / norm(v);

// ---- derived layout ------------------------------------------------------
tube_w = board_w + 2 * fit;          // OLED tube interior, Y
tube_h = board_h + 2 * fit;          // ... and Z
y_t = end_out + wall + tube_w / 2;   // tube axis (optics clear the end piece)
seat_d = lens_d + lens_fit;
beam_d = lens_d - 2 * lens_lip + 0.5;
arm_r = seat_d / 2 + wall;           // lateral arm half-width (x)
x_f = -hinge_to_lens_front - arm_r - 1.5;     // fold mirror + combiner, 1.5 clear of the lens

pupil = [-hinge_to_lens_front + eye_relief, -pupil_in, -pupil_down];
D = pupil[0] - x_f;
comb = [x_f, pupil[1] + D * tan(image_out), pupil[2] + D * tan(image_up)];
z_ax = comb[2];                                // optical axis height = split plane

// combiner orientation: the normal bisects "in" (travelling -Y) and "out" (to the pupil)
o_dir = unit(pupil - comb);
n_c = unit(o_dir - [0, -1, 0]);
u_c = unit(cross([0, 0, 1], n_c));             // along the plate, horizontal
v_c = cross(n_c, u_c);                         // along the plate, up
hz = comb_h / 2 * v_c[2] + comb_t / 2 * abs(n_c[2]);   // plate's top edge above its centre
cf = comb_w / 2 + 1;                           // holder slab half-size (x and y)

mir_half = mirror_w / (2 * sqrt(2));
// Split focus between a (OLED to fold) and b (fold to lens): the lens goes as far along
// the arm toward the combiner as the focus allows, because every mm it moves widens the
// part of the screen you can see. The OLED keeps 3 mm clear of the mirror.
a_min = mir_half + 3;
b_min = mir_half + 0.8;
y_arm_end = comb[1] + comb_w / 2 * abs(u_c[1]) - 1;  // arm stops just short of the glass
b_max = y_t - y_arm_end - lens_edge_t - wall - 2;
b = max(b_min, min(focus - a_min, b_max));     // fold centre to lens flat face (along -Y)
a = focus - b;                                 // OLED glass to fold centre (along -X)
x_oled = x_f + a;
x_bb = x_oled + oled_stack_t;                  // OLED board back
y_lf = y_t - b;                                // lens flat face (faces the fold)
opt_h = max(tube_h / 2, seat_d / 2, mirror_h / 2 + slot_fit) + wall;
slab_z0 = hz - 0.8;                            // slab inner face: glass edge sinks 0.8 into it
arm_hh = max(opt_h, slab_z0 + slab_t + fit + 1.6);   // lateral arm half-height (room for the slab slots)
mort = 5;                                      // slab tongue length into the arm

bay_t = max(batt_t + wire_gap, xiao_t + 0.4);
elec_h = max(batt_h, xiao_w) / 2 + fit + wall;
x_e0 = x_bb + 4;                               // electronics start (after the OLED wall)
x_div = x_e0 + wall + batt_l + 2 * fit;        // battery | XIAO divider, 4 thick for a screw
x_end = x_div + 4 + xiao_l + 2 * fit + wall;
zo0 = z_ax - opt_h;  zo1 = z_ax + opt_h;       // optics block
// [x, y, head on top]: S3 goes in from below, where the bottom half is thin
screws = [[x_f - 4.5, y_t + 4.5, true], [x_bb + 2, y_t + 3.5, true], [x_div + 2, wall + bay_t / 2, false]];

path_eye = (y_lf - lens_edge_t - comb[1]) + norm(pupil - comb);
fov_seen = 2 * atan((lens_d - 2 * lens_lip + 4) / 2 / path_eye);
fov_screen = 2 * atan(8.6 / 2 / focus);        // 0.42" active area is about 8.6 mm wide

assert(a > mir_half + 2, "focus too short for the fold: OLED would hit the mirror");
assert(zo1 < arm_h / 2 + fit, "optics reach above the arm: lower image_up or raise pupil_down");
echo(str("combiner ", round(comb[1] - pupil[1]), " mm outward and ", round(comb[2] - pupil[2]), " mm above your pupil, ", round(D), " mm in front"));
echo(str("lens -> eye path ", round(path_eye), " mm: about ", round(fov_seen), " deg of view vs ", round(fov_screen), " deg of screen"));
echo(str("module ", round(x_end - (x_f - arm_r)), " mm long, ", round(elec_h - min(zo0, -elec_h)), " mm tall; reaches ", round(cf - comb[1]), " mm in from the arm"));

// ---- solids ----------------------------------------------------------------
module optics_solid() {
  // OLED tube + fold corner, joined to the arm channel behind the hinge
  translate([x_f - arm_r, end_out, zo0]) cube([x_e0 - (x_f - arm_r), y_t + tube_w / 2 + wall - end_out, 2 * opt_h]);
  translate([clip_x0, 0, zo0]) cube([x_e0 - clip_x0, end_out + eps, 2 * opt_h]);
  // lateral arm, out to just short of the combiner
  translate([x_f - arm_r, y_arm_end, z_ax - arm_hh]) cube([2 * arm_r, end_out - y_arm_end + eps, 2 * arm_hh]);
}

module elec_solid() translate([x_e0 - eps, 0, -elec_h]) cube([x_end - x_e0 + eps, 2 * wall + bay_t, 2 * elec_h]);

arm_floor = -arm_h / 2 - fit - wall;
clip_w = arm_t + fit + wall;
// arm channel, with a 45 deg chamfer under it down to the body so it never prints in mid-air
module clip_solid() hull() {
  translate([clip_x0, -clip_w, arm_floor]) cube([x_end - clip_x0, clip_w + eps, arm_h + fit + wall]);
  translate([clip_x0, -eps, arm_floor - clip_w]) cube([x_end - clip_x0, eps * 2, clip_w]);
}

// ---- cavities ----------------------------------------------------------------
module comb_glass(grow = 0)
  multmatrix([[u_c[0], n_c[0], v_c[0], comb[0]], [u_c[1], n_c[1], v_c[1], comb[1]],
              [u_c[2], n_c[2], v_c[2], comb[2]], [0, 0, 0, 1]])
    cube([comb_w + 2 * grow, comb_t + 2 * grow, comb_h + 2 * grow], center = true);

module optics_cut() {
  // OLED pocket + tube to the fold; behind the fold mirror stays solid
  translate([x_oled - 1, y_t - tube_w / 2, z_ax - tube_h / 2]) cube([x_bb - x_oled + 1, tube_w, tube_h]);
  intersection() {
    translate([x_f - tube_w / 2, y_t - tube_w / 2, z_ax - tube_h / 2]) cube([x_oled - x_f + tube_w / 2, tube_w, tube_h]);
    translate([x_f, y_t, zo0 - 1]) rotate(45) translate([-50, -50, 0]) cube([100, 50, 2 * opt_h + 2]);  // light side
  }
  translate([x_f, y_t, z_ax]) rotate(45) cube([mirror_w + 2 * slot_fit, mirror_t + slot_fit, mirror_h + 2 * slot_fit], center = true);
  // lens seat (flat face toward the fold), lip, then the collimated beam to the end
  translate([x_f, y_lf + 1, z_ax]) rotate([90, 0, 0]) cylinder(d = seat_d, h = 1 + lens_edge_t);
  translate([x_f, y_lf, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d - 2 * lens_lip, h = 2 * lens_edge_t + wall);
  translate([x_f, y_lf - lens_edge_t - wall, z_ax]) rotate([90, 0, 0]) cylinder(d = beam_d, h = y_lf - y_arm_end + 1);
  // slots for the combiner holder slabs
  for (s = [-1, 1]) translate([x_f - cf - fit, y_arm_end - 1, z_ax + s * (slab_z0 + slab_t / 2) - (slab_t + 2 * fit) / 2])
    cube([2 * cf + 2 * fit, mort + 1, slab_t + 2 * fit]);
  // OLED wires through the back wall into the battery bay
  translate([x_bb - 1, y_t - 3.5, z_ax - tube_h / 2 + 1]) cube([x_e0 - x_bb + 2, 3.5, tube_h - 2]);
}

module elec_cut() {
  translate([x_e0 + wall, wall, -(batt_h / 2 + fit)]) cube([batt_l + 2 * fit, bay_t, batt_h + 2 * fit]);
  translate([x_div + 4, wall, -(xiao_w / 2 + fit)]) cube([xiao_l + 2 * fit, bay_t, xiao_w + 2 * fit]);
  translate([x_div - 1, wall + bay_t - wire_gap, -3]) cube([6, wire_gap, 6]);       // to the XIAO
  translate([x_end - wall - 1, wall, -4.8]) cube([wall + 2, bay_t, 9.6]);            // USB-C
}

module clip_cut() {
  // open-topped channel; two 0.4 mm lips at the top hold the arm down
  difference() {
    translate([clip_x0 - 1, -arm_t - fit, -arm_h / 2 - fit]) cube([x_end - clip_x0 + 2, arm_t + fit + eps, 50]);
    for (y = [-arm_t - fit - eps, -snap]) translate([clip_x0 - 2, y, arm_h / 2 + fit]) cube([x_end - clip_x0 + 4, snap + 2 * eps, wall]);
  }
}

module body() difference() {
  union() { optics_solid(); elec_solid(); clip_solid(); }
  optics_cut(); elec_cut(); clip_cut();
}

// ---- halves --------------------------------------------------------------
function top_at(x) = x < x_e0 ? zo1 : elec_h;

module top() difference() {
  intersection() { body(); translate([-200, -200, z_ax]) cube([400, 400, 100]); }
  for (s = screws) translate([s[0], s[1], 0])
    if (s[2]) {
      translate([0, 0, z_ax - 1]) cylinder(d = m2_clear, h = 100);
      translate([0, 0, top_at(s[0]) - cbore]) cylinder(d = m2_head + 0.4, h = 100);
    } else translate([0, 0, z_ax - 1]) cylinder(d = m2_pilot, h = 7);
}
module bottom() difference() {
  intersection() { body(); translate([-200, -200, z_ax - 100]) cube([400, 400, 100]); }
  for (s = screws) translate([s[0], s[1], 0])
    if (s[2]) translate([0, 0, z_ax - 6]) cylinder(d = m2_pilot, h = 7);
    else translate([0, 0, -100]) cylinder(d = m2_clear, h = 100 + z_ax + 1);
}

// ---- combiner holder slabs ------------------------------------------------
// s = +1 top, -1 bottom: slab + tongue, the glass edge's slot cut into its inner face.
module comb_slab(s) difference() {
  translate([x_f - cf, comb[1] - cf, z_ax + (s > 0 ? slab_z0 : -slab_z0 - slab_t)])
    cube([2 * cf, y_arm_end + mort - (comb[1] - cf), slab_t]);
  comb_glass(slot_fit / 2);
}

// ---- assembly with ghosts -----------------------------------------------
module assembly() {
  color("#2f7d5b") bottom();
  color("#3d9a72", 0.85) top();
  color("#c9a227") { comb_slab(1); comb_slab(-1); }
  %translate([-2, -arm_t, -arm_h / 2]) cube([x_end + 20, arm_t, arm_h]);                  // temple arm
  %translate([-hinge_to_lens_front, -60, -30]) cube([2, 60, 40]);                         // glasses lens, front face at its -X side
  %translate(pupil) sphere(2);                                                            // pupil
  %translate([x_oled, y_t - board_w / 2, z_ax - board_h / 2]) cube([oled_stack_t, board_w, board_h]);
  %translate([x_f, y_lf, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d, h = lens_edge_t);
  %translate([x_f, y_t, z_ax]) rotate(45) cube([mirror_w, mirror_t, mirror_h], center = true);
  %comb_glass();
  %translate([x_e0 + wall + fit, wall, -batt_h / 2]) cube([batt_l, batt_t, batt_h]);
  %translate([x_div + 4 + fit, wall, -xiao_w / 2]) cube([xiao_l, xiao_t, xiao_w]);
  %hull() { translate([x_oled, y_t, z_ax]) sphere(0.4); translate([x_f, y_t, z_ax]) sphere(0.4); }
  %hull() { translate([x_f, y_t, z_ax]) sphere(0.4); translate(comb) sphere(0.4); }
  %hull() { translate(comb) sphere(0.4); translate(pupil) sphere(0.4); }
}

if (part == "all") assembly();
else if (part == "top") top();
else if (part == "bottom") bottom();
else if (part == "top_print") translate([0, 0, -z_ax]) top();                  // split face down
else if (part == "bottom_print") rotate([180, 0, 0]) translate([0, 0, -z_ax]) bottom();
else if (part == "comb_top") comb_slab(1);
else if (part == "comb_bottom") comb_slab(-1);
else if (part == "comb_print") {                                                // both slabs flat, slots up
  rotate([180, 0, 0]) translate([0, 0, -(z_ax + slab_z0 + slab_t)]) comb_slab(1);
  translate([0, 2 * cf + 10, -(z_ax - slab_z0 - slab_t)]) comb_slab(-1);
}
