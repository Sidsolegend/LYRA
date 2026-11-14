// =====================================================================
//  LYRA glasses — optics bench jig
//  A small optical rail for finding where the OLED, lens and combiner
//  must sit before the temple module is designed around those numbers.
//
//  Layout (rail along X, you sit on the -Y side looking +Y):
//
//      you (-Y)   combiner ---- lens | ====== OLED carriage ======>  +X
//                  (peg)        flat face = 0 on the scale
//
//  * The 12 mm lens is fixed in the rail, FLAT face toward the OLED, at x = 0.
//  * The OLED carriage's pointer marks the OLED GLASS face, so the scale
//    reads the lens-to-OLED distance (the number the CAD needs). Measure
//    your module from board back to glass front and set oled_stack_t.
//  * The combiner holder turns on a peg; its pointer reads the plate angle
//    to the rail (45 = straight back toward your eye). Its distance from the
//    lens does not change focus, so it has no scale.
//  * 1/4"-20 nut trap under the lens: put the jig on a phone tripod at eye
//    height. M3 screws (self-tapping into 2.6 mm holes) lock the carriages.
//
//  part = "all" | "rail" | "oled_carriage" | "combiner_carriage"
//       | "combiner_holder" | "plate"   (plate = every part laid out for printing)
//  Every part is modelled in its print pose except in "all".
// =====================================================================

part = "all";
oled = "042";         // "042" = 0.42" 72x40 module, "091" = 0.91" 128x32 strip

/* [Lens] */
lens_d      = 10.0;   // plano-convex lens diameter (10 mm f=40; 12 mm lenses: set 12 and lens_edge_t 2.0)
lens_edge_t = 1.7;    // edge thickness (flat face to where the curve meets the rim)
lens_fit    = 0.2;    // diametral clearance in the bore
lens_lip    = 1.0;    // radial lip the curved side rests on

/* [OLED module: measure yours] */
board_w = oled == "091" ? 38.0 : 12.0;   // along Y
board_h = oled == "091" ? 12.0 : 11.0;   // along Z
board_t = 1.2;                           // PCB thickness (pocket depth)
oled_stack_t = oled == "091" ? 2.6 : 2.2; // board back to glass front
aa_dy = 0;   // active-area centre minus board centre, sideways
aa_dz = 0;   // ... and up
pin_ledge = 1.5;  // board rests on this ledge; the rest is a window for pins and wires

/* [Combiner] */
comb_w = 22;  comb_h = 22;   // a 22 x 22 cover slip or beamsplitter plate
comb_t = 1.1;                // plate thickness (cover slip: 0.15, wedge it with tape)

/* [Rail and carriages] */
rail_x0 = -35;  rail_x1 = 70;
base_t = 8;  base_y0 = -19;  base_y1 = 13;      // base bar; scale on the -Y ledge
dt_bot = 8;  dt_top = 12;  dt_h = 4;            // dovetail, narrow at the bottom
slide_fit = 0.2;  gap_z = 0.4;  roof = 3;  sad_w = 17;
peg_d = 4;  peg_h = 3.2;  peg_fit = 0.25;   // peg stays under the combiner slot floor
m3_tap = 2.6;
tripod = true;

$fn = 64;
eps = 0.01;

// ---- derived heights -------------------------------------------------
dt_z1  = base_t + dt_h;                 // dovetail top
sad_z0 = base_t + gap_z;                // carriage bottom (print bed)
sad_z1 = dt_z1 + slide_fit + roof;      // carriage top
slot_floor = 3.7;                       // holder: platform top to combiner bottom
axis_z = sad_z1 + slot_floor + comb_h / 2;   // optical axis height above the desk

// ---- helpers ---------------------------------------------------------
// 2D (y, z) profile extruded along +X from x0 for len.
module xprofile(x0, len) translate([x0, 0, 0]) rotate([90, 0, 90]) linear_extrude(len) children();

module dovetail2d(down = 0)
  polygon([[-dt_bot / 2, base_t - down], [dt_bot / 2, base_t - down],
           [dt_bot / 2, base_t], [dt_top / 2, dt_z1], [-dt_top / 2, dt_z1], [-dt_bot / 2, base_t]]);

// Horizontal bore with a 45 deg roof, so it prints without sagging onto the lens.
module teardrop2d(d) hull() { circle(d = d); translate([0, d / 2 * sqrt(2) - eps]) square(eps * 2, center = true); }

module channel(x0, len) xprofile(x0, len) offset(delta = slide_fit) dovetail2d(down = 2);

// ---- rail (lens fixed in it) -----------------------------------------
lens_plate_t = 7;     // also houses the tripod screw's tip
module rail() difference() {
  union() {
    translate([rail_x0, base_y0, 0]) cube([rail_x1 - rail_x0, base_y1 - base_y0, base_t]);
    xprofile(rail_x0, rail_x1 - rail_x0) dovetail2d();
    translate([-lens_plate_t, -11, 0]) cube([lens_plate_t, 22, axis_z + lens_d / 2 + 3]);
  }
  // lens seat from the OLED side, then the lip's aperture
  xprofile(-lens_edge_t, lens_edge_t + 1) translate([0, axis_z]) teardrop2d(lens_d + lens_fit);
  xprofile(-lens_plate_t - 1, lens_plate_t + 2) translate([0, axis_z]) teardrop2d(lens_d - 2 * lens_lip);
  // scale: mm from the lens flat face, ticks on the -Y ledge
  for (i = [0 : rail_x1 - 3]) {
    L = i % 10 == 0 ? 3.5 : (i % 5 == 0 ? 2.5 : 1.5);
    translate([i - 0.2, -9.5 - L, base_t - 0.5]) cube([0.4, L, 1]);
  }
  for (i = [0 : 10 : rail_x1 - 5])
    translate([i, -16.5, base_t - 0.5]) linear_extrude(1)
      text(str(i), size = 2.5, halign = "center", valign = "center");
  if (tripod) {
    translate([-lens_plate_t / 2, 0, -eps]) cylinder(d = 11.11 / cos(30) + 0.3, h = 5.8, $fn = 6);
    translate([-lens_plate_t / 2, 0, -eps]) cylinder(d = 6.6, h = dt_z1 - 0.5);        // 6 mm past the nut
    translate([-lens_plate_t / 2, 0, dt_z1 - 0.5 - eps]) cylinder(d1 = 6.6, d2 = 0, h = 3.3);   // 45 deg roof
  }
}

// ---- OLED carriage (x = 0 is its lens-facing plate face) -------------
car_len = 16;  plate_t = 4;
pw = max(board_w + 6, 20);
oled_ptr = board_t - oled_stack_t;      // glass face, relative to the plate face
module oled_carriage() difference() {
  union() {
    translate([0, -sad_w / 2, sad_z0]) cube([car_len, sad_w, sad_z1 - sad_z0]);
    // plate: saddle width at the roof, widening at 45 deg so it prints without supports
    hull() {
      translate([0, -sad_w / 2, sad_z0]) cube([plate_t, sad_w, sad_z1 - sad_z0]);
      translate([0, -pw / 2, sad_z1 + (pw - sad_w) / 2]) cube([plate_t, pw, eps]);
      translate([0, -pw / 2, axis_z - aa_dz + board_h / 2 + 3 - eps]) cube([plate_t, pw, eps]);
      translate([0, -sad_w / 2, axis_z - aa_dz + board_h / 2 + 3 - eps]) cube([plate_t, sad_w, eps]);
    }
    translate([car_len - 4, 0, sad_z1 - eps]) cylinder(d = 7, h = 4);           // screw boss
    // pointer at the glass face, over the scale
    translate([0, 0, sad_z0]) linear_extrude(1.2) hull() {
      translate([oled_ptr - 2.5, -sad_w / 2]) square([max(5, 3 - oled_ptr + 2.5), 2]);
      translate([oled_ptr, -10.3]) circle(d = 0.4, $fn = 8);
    }
  }
  channel(-1, car_len + 2);
  translate([-1, -aa_dy - (board_w + 0.3) / 2, axis_z - aa_dz - (board_h + 0.3) / 2])
    cube([board_t + 1, board_w + 0.3, board_h + 0.3]);
  // pin window, with a 45 deg peaked roof (capped 1.2 mm under the plate top, so a
  // wide 0.91" window leaves a short bridge instead of cutting the plate in two)
  ww = board_w - 2 * pin_ledge;  wh = board_h - 2 * pin_ledge;
  xprofile(-1, plate_t + 2) translate([-aa_dy, axis_z - aa_dz]) intersection() {
    hull() {
      square([ww, wh], center = true);
      translate([0, wh / 2 + ww / 2 - eps]) square(eps * 2, center = true);
    }
    square([ww + 2, 2 * (board_h / 2 + 3 - 1.2)], center = true);
  }
  translate([car_len - 4, 0, dt_z1 - 1]) cylinder(d = m3_tap, h = 20);
}

// ---- combiner carriage (origin = peg axis) ---------------------------
cc_x = 13;  cc_y0 = -21;
scale_r0 = 13.5;  scale_r1 = 16;
module combiner_carriage() difference() {
  union() {
    // solid down to the bed: the platform over the scale side needs no supports
    translate([-cc_x, cc_y0, sad_z0]) cube([2 * cc_x, sad_w / 2 - cc_y0, sad_z1 - sad_z0]);
    translate([0, 0, sad_z1 - eps]) cylinder(d = peg_d, h = peg_h);
  }
  channel(-cc_x - 1, 2 * cc_x + 2);
  translate([-10, 4, dt_z1 - 1]) cylinder(d = m3_tap, h = 20);
  // plate angle: pointer at -90 + d means the plate is at 45 + d to the rail
  for (d = [-15 : 2.5 : 15]) {
    r1 = d == 0 ? scale_r1 + 1 : (d % 5 == 0 ? scale_r1 : scale_r0 + 1.5);
    rotate(-90 + d) translate([scale_r0, -0.2, sad_z1 - 0.5]) cube([r1 - scale_r0, 0.4, 1]);
  }
  for (d = [-15, 0, 15]) rotate(-90 + d) translate([scale_r1 + 3, 0, sad_z1 - 0.5])
    rotate(90 - d) linear_extrude(1) text(str(45 + d), size = 2.2, halign = "center", valign = "center");
}

// ---- combiner holder (origin = peg axis, z = 0 on the platform) ------
// plate_w / plate_h: the plate this holder takes. A plate shorter than comb_h stands on a
// raised slot floor, so its centre stays on the optical axis (15 x 15: plate_w = plate_h = 15).
plate_w = comb_w;  plate_h = comb_h;
comb_slot = comb_t + 0.3;
post_in = plate_w / 2 + 0.25;          // inner face of each post
plate_floor = slot_floor + (comb_h - plate_h) / 2;
module combiner_holder() rotate(45) difference() {
  union() {
    cylinder(r = 7.5, h = 2);
    rotate(-135) hull() {                               // pointer, reads on the scale
      translate([0, -1.5, 0]) cube([eps, 3, 2]);
      translate([scale_r0 - 0.3, 0, 0]) cylinder(d = 0.4, h = 2, $fn = 8);
    }
    translate([-(post_in + 3), -2, 0]) cube([2 * (post_in + 3), 4, plate_floor + 1.5]);
    for (s = [-1, 1]) translate([s > 0 ? post_in : -post_in - 3, -2, 0])
      cube([3, 4, plate_floor + plate_h + 1]);
  }
  translate([0, 0, -eps]) cylinder(d = peg_d + peg_fit, h = peg_h + 0.3);
  translate([0, 0, peg_h + 0.3 - eps]) cylinder(d1 = peg_d + peg_fit, d2 = 0, h = (peg_d + peg_fit) / 2);   // 45 deg roof
  // the combiner stands in a slot along the bar and up both posts
  translate([-(post_in + 1.5), -comb_slot / 2, plate_floor]) cube([2 * post_in + 3, comb_slot, plate_h + 5]);
}

// ---- assembly ---------------------------------------------------------
focus = 23;     // example: OLED glass 23 mm from the lens
comb_x = -20;
module assembly() {
  color("#5b6770") rail();
  color("#2f7d5b") translate([focus - oled_ptr, 0, 0]) oled_carriage();
  color("#4d4fa8") translate([comb_x, 0, 0]) combiner_carriage();
  color("#c9a227") translate([comb_x, 0, sad_z1]) combiner_holder();
  // ghosts: lens, OLED module, combiner plate, light path
  %translate([-lens_edge_t, 0, axis_z]) rotate([0, 90, 0]) cylinder(d = lens_d, h = lens_edge_t);
  %translate([focus, -aa_dy - board_w / 2, axis_z - aa_dz - board_h / 2]) cube([oled_stack_t, board_w, board_h]);
  %translate([comb_x, 0, sad_z1 + slot_floor]) rotate(45) translate([-comb_w / 2, -comb_t / 2, 0]) cube([comb_w, comb_t, comb_h]);
  %hull() { translate([focus, 0, axis_z]) sphere(0.5); translate([comb_x, 0, axis_z]) sphere(0.5); }
  %hull() { translate([comb_x, 0, axis_z]) sphere(0.5); translate([comb_x, -40, axis_z]) sphere(0.5); }
}

// ---- print poses: flat side down, nothing in mid-air -------------------
module print_rail() rail();
module print_oled_carriage() translate([0, 0, -sad_z0]) oled_carriage();
module print_combiner_carriage() translate([0, 0, -sad_z0]) combiner_carriage();
module print_combiner_holder() combiner_holder();

if (part == "all") assembly();
else if (part == "rail") print_rail();
else if (part == "oled_carriage") print_oled_carriage();
else if (part == "combiner_carriage") print_combiner_carriage();
else if (part == "combiner_holder") print_combiner_holder();
else if (part == "plate") {
  print_rail();
  translate([0, 30, 0]) print_oled_carriage();
  translate([45, 55, 0]) print_combiner_carriage();
  translate([-22, 62, 0]) print_combiner_holder();
}
