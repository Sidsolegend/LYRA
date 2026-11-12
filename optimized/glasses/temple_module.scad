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
//  part = "all" | "top" | "bottom" | "cage"
//       | "top_print" | "bottom_print" | "cage_print"
//       | "head_top_print" | "head_bottom_print"   optics end only: fit + optical test
//       | "clip_coupon"                            10 mm of the arm channel: fit test
//       | "fc_parts" | "fc_frame" | "fc_beam"      fit checks: must render EMPTY (verify.py)
// =====================================================================

part = "all";

/* [Glasses: MEASURE] */
arm_t = 4.0;              // temple arm thickness (sideways)
arm_h = 8.0;              // temple arm height
hinge_to_lens_front = 10; // hinge axis to the lens front face at its outer edge, along the arm
front_clear = 3.0;        // how far the lens bulges / the rim sticks out in front of that, plus 1.5
end_out = 1.0;            // how far the hinge / end piece sticks out past the arm's outer face
clip_x0 = 3;              // arm channel starts this far behind the hinge (clear of the barrel)
pupil_in = 38;            // arm outer face to your pupil centre, sideways
pupil_down = 12;          // arm centre line down to your pupil centre
eye_relief = 14;          // lens front face to the pupil (lens thickness + vertex distance)

/* [Where the text appears] */
image_out = 10;           // degrees outward from straight ahead
image_up = 10;            // degrees upward

/* [Optics: from the bench jig] */
focus = 38.0;             // OLED glass to lens flat face (bench scale reading; f=40 lens)
lens_d = 12.0;  lens_edge_t = 2.0;  lens_fit = 0.2;  lens_lip = 1.0;
board_w = 12.0;  board_h = 11.0;  oled_stack_t = 2.2;   // 0.42" module: MEASURE yours
pin_room = 1.0;                                    // behind the board for solder joints
act_w = 8.6;  act_h = 4.8;                         // lit area of the 0.42" panel
mirror_w = 14;  mirror_h = 10;  mirror_t = 1.0;    // fold mirror (1 mm acrylic mirror, cut to size)
comb_w = 15;  comb_h = 15;  comb_t = 1.1;          // combiner: 15 x 15 x 1.1 beamsplitter plate

/* [Electronics] */
xiao_l = 21.0;  xiao_w = 17.8;  xiao_t = 4.5;      // XIAO ESP32-S3, standing, USB-C down
batt_l = 30;  batt_h = 15;  batt_t = 4;            // 401530 LiPo, about 150 mAh
sw_l = 8.6;  sw_w = 3.7;  sw_h = 3.6;              // SS12D00 slide switch body: MEASURE yours
wire_gap = 1.5;                                    // beside the battery / under the XIAO

/* [Shell] */
wall = 1.2;  fit = 0.2;  slot_fit = 0.3;  snap = 0.4;
rail_t = 2.0;  groove = 0.8;                       // cage rails; how deep the combiner sits in the upper one
mort = 5;  slide = 1.5;                            // rail tongue length in the housing; focus travel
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
bay_t = max(batt_t, xiao_t - 1) + wire_gap;
elec_in = max(xiao_l, batt_h) / 2 + fit;       // bay half-height
elec_h = elec_in + wall;
back_t = m2_head + 0.4 + 1.2;                  // wall behind the OLED (takes a screw)
post_t = m2_head + 0.4 + 1.6;                  // screw posts
yb0 = end_out + wall;                          // bays' inner wall
y_box = yb0 + bay_t + wall;                    // electronics outer face
x_b0 = x_bb + back_t;                          // battery bay
x_b1 = x_b0 + batt_l + 2 * fit;
x_x0 = x_b1 + post_t;                          // XIAO bay
x_x1 = x_x0 + xiao_w + 2 * fit;
x_end = x_x1 + post_t;
sw_x = x_b1 - sw_l / 2 - 1.0;                  // switch centre, top of the battery bay

// ---- arm channel ---------------------------------------------------------------
arm_floor = -arm_h / 2 - fit - wall;
clip_top = arm_h / 2 + fit + wall;
clip_w = arm_t + fit + wall;

// [x, y]; all four go in from the top
screws = [[x_f - 5.5, y_t + 4.8], [x_bb + back_t / 2, y_t + 2.5],
          [x_b1 + post_t / 2, yb0 + bay_t / 2], [x_x1 + post_t / 2, yb0 + bay_t / 2]];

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
echo(str("housing ", round(x_end - hx0), " mm long, ", round(2 * elec_h), " mm tall, ", round(y_out - end_out), " mm proud at the front; cage reaches ", round(-y_far), " mm in from the arm"));

// =====================================================================
//  Housing
// =====================================================================
module housing_solid() {
  // optics block
  translate([hx0, end_out, z_ax - opt_h]) cube([x_bb + back_t - hx0, y_out - end_out, 2 * opt_h]);
  // electronics box
  translate([x_bb, end_out, z_ax - elec_h]) cube([x_end - x_bb, y_box - end_out, 2 * elec_h]);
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
  translate([x_b1 - 0.1, yb0, z_ax - elec_in]) cube([post_t + 0.2, bay_t, 2.5]);
  // switch lever through the roof
  translate([sw_x - 2.6, yb0 + (sw_w + fit) / 2 - 1.2, z_ax + elec_in - 0.1]) cube([5.2, 2.4, wall + 1]);
  // antenna lead out of the top of the XIAO bay (the antenna sticks on the outer face)
  translate([(x_x0 + x_x1) / 2 - 1.5, yb0 + bay_t - 0.1, z_ax + elec_in - 3]) cube([3, wall + 1, 2.5]);
}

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
  intersection() { switch_wedge(); translate([x_b0, yb0, z_ax]) cube([x_b1 - x_b0, bay_t, elec_in]); }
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
// in front of the pupil. The combiner hangs in the upper groove: fix it with a drop of glue.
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

// =====================================================================
//  Ghosts (bought parts, your glasses, the light), assembly, fit checks
// =====================================================================
module g_oled() translate([x_oled, y_t - board_w / 2, z_ax - board_h / 2]) cube([oled_stack_t, board_w, board_h]);
module g_lens() translate([x_f, y_lf, z_ax]) rotate([90, 0, 0]) cylinder(d = lens_d, h = lens_edge_t);
module g_mirror() translate([x_f, y_t, z_ax]) rotate(45) cube([mirror_w, mirror_t, mirror_h], center = true);
module g_batt() translate([x_b0 + fit, yb0, z_ax - elec_in]) cube([batt_l, batt_t, batt_h]);
module g_xiao() translate([x_x0 + fit, yb0 + wire_gap, z_ax - xiao_l / 2]) cube([xiao_w, xiao_t - 1, xiao_l]);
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

module assembly() {
  color("#2f7d5b") bottom();
  color("#3d9a72", 0.8) top();
  color("#c9a227") cage();
  %g_arm(); %g_frame(); %g_oled(); %g_lens(); %g_mirror(); %comb_glass(); %g_batt(); %g_xiao(); %g_switch();
  %translate(pupil) sphere(2);
  %hull() { translate([x_oled, y_t, z_ax]) sphere(0.4); translate([x_f, y_t, z_ax]) sphere(0.4); }
  %hull() { translate([x_f, y_t, z_ax]) sphere(0.4); translate(comb) sphere(0.4); }
  %hull() { translate(comb) sphere(0.4); translate(pupil) sphere(0.4); }
}

module printed() { housing(); cage(); }
module head_cut() translate([-200, -200, -200]) cube([200 + x_bb + back_t, 400, 400]);
module flip() rotate([180, 0, 0]) children();

if (part == "all") assembly();
else if (part == "top") top();
else if (part == "bottom") bottom();
else if (part == "cage") cage();
else if (part == "top_print") translate([0, 0, -z_ax]) top();                        // split face down
else if (part == "bottom_print") flip() translate([0, 0, -z_ax]) bottom();
else if (part == "cage_print") translate([0, 0, x_f + arm_r]) rotate([0, 90, 0]) cage();   // rails on edge, groove mouths up
else if (part == "head_top_print") translate([0, 0, -z_ax]) intersection() { top(); head_cut(); }
else if (part == "head_bottom_print") flip() translate([0, 0, -z_ax]) intersection() { bottom(); head_cut(); }
else if (part == "clip_coupon") translate([0, 0, -z_ax]) intersection() {
  top(); translate([x_b0 + 8, -50, -100]) cube([10, 50 + yb0, 200]);
}
else if (part == "fc_parts") intersection() {
  printed();
  union() { g_oled(); g_lens(); g_mirror(); comb_glass(); g_batt(); g_xiao(); g_switch(); }
}
else if (part == "fc_frame") intersection() { printed(); union() { g_arm(); g_frame(); } }
else if (part == "fc_beam") intersection() { printed(); g_beam(); }
