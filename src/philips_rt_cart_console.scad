// Philips-RT Hexadecimal Ultrasound Cart, Tip-Safe Wheelbase & Tactile/Hex Console
// Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.

$fn = 48;

// IEC 60601-1 Tip-Stable Wheelbase Dimensions (mm)
base_width_mm   = 580.0;
base_length_mm  = 680.0;
caster_diam_mm  = 125.0;
deck_height_mm  = 860.0;  // Ergonomic standing/seated physician height

module locking_caster() {
    color([0.22, 0.25, 0.30]) {
        // Dual medical caster wheel
        rotate([0, 90, 0])
            cylinder(h=36, r=caster_diam_mm/2, center=true);
        // Swivel fork & foot brake pedal
        translate([0, 0, caster_diam_mm/2])
            cylinder(h=35, r=24, center=true);
        translate([0, -42, 28])
            cube([26, 38, 10], center=true);
    }
}

module tip_safe_wheelbase() {
    // Low-CG weighted H-frame base (keeps center of gravity < 320mm for 10-deg tilt compliance)
    color([0.90, 0.92, 0.94]) {
        // Left & right outrigger legs
        for (x_pos = [-base_width_mm/2 + 45, base_width_mm/2 - 45]) {
            translate([x_pos, 0, caster_diam_mm + 35])
                cube([75, base_length_mm - 60, 55], center=true);
        }
        // Heavy central cross-bridge housing IEC 60601-1 isolation transformer & NVIDIA RTX bay
        translate([0, 40, caster_diam_mm + 95])
            cube([base_width_mm - 90, 360, 175], center=true);
    }

    // Four 125mm locking medical casters at extreme corners
    for (x_pos = [-base_width_mm/2 + 45, base_width_mm/2 - 45]) {
        for (y_pos = [-base_length_mm/2 + 55, base_length_mm/2 - 55]) {
            translate([x_pos, y_pos, caster_diam_mm/2])
                locking_caster();
        }
    }
}

module ergonomic_column_and_probe_holders() {
    // Angled central riser column
    color([0.88, 0.90, 0.93])
    translate([0, 95, (deck_height_mm + 220)/2])
        rotate([8, 0, 0])
        cube([170, 140, deck_height_mm - 200], center=true);

    // Side transducer cup holders (left & right of control deck)
    color([0.20, 0.25, 0.32])
    for (side = [-1, 1]) {
        translate([side * 245, -75, deck_height_mm - 10])
        difference() {
            cylinder(h=65, r=32, center=true);
            translate([0, 0, 6])
                cylinder(h=60, r=25, center=true);
        }
    }
}

module tactile_control_deck() {
    // Physician control surface with physical rotary knobs, TGC sliders, and sealed buttons
    translate([0, -75, deck_height_mm])
    rotate([-12, 0, 0]) {
        // Main Philips-styled console housing + front grab handle
        color([0.93, 0.94, 0.96])
            cube([440, 290, 48], center=true);

        // Front ergonomic transport handle bar
        color([0.25, 0.30, 0.36])
        translate([0, -168, -4])
            cube([380, 22, 22], center=true);

        // 4 Physical 16-Detent Hex Rotary Knobs (Gain, Depth, Focus, Cineloop)
        color([0.15, 0.45, 0.75])
        for (i = [-1.5, -0.5, 0.5, 1.5]) {
            translate([i * 85, -75, 36])
                cylinder(h=24, r=20, center=true);
        }

        // 6 Physical TGC (Time Gain Compensation) Depth Sliders
        color([0.20, 0.22, 0.26])
        for (s = [0 : 5]) {
            translate([115, -15 + s * 18, 30])
                cube([55, 6, 12], center=true);
        }

        // Sealed Silicone Tactile Pushbuttons (FREEZE, SAVE, B-MODE, DOPPLER, ZOOM, PRESET)
        color([0.12, 0.65, 0.45])
        translate([-120, 35, 28])
            cube([68, 42, 10], center=true); // Large FREEZE key

        color([0.22, 0.28, 0.35])
        for (bx = [-35, 35]) {
            for (by =) {
                translate([bx, by, 28])
                    cube([54, 24, 10], center=true);
            }
        }
    }
}

module hex_touchscreen_display() {
    // 21.5-inch 16-State Hexadecimal Capacitive/Resistive Clinical Touchscreen on Articulating Arm
    translate([0, 45, deck_height_mm + 275])
    rotate([-10, 0, 0]) {
        // Philips-styled bezel
        color([0.14, 0.16, 0.20])
            cube([520, 28, 325], center=true);
        // Active 0.0V-1.0V Hex Touch Panel
        color([0.04, 0.12, 0.22])
        translate([0, -15, 0])
            cube([485, 3, 285], center=true);
    }
}

// Assemble full cart
tip_safe_wheelbase();
ergonomic_column_and_probe_holders();
tactile_control_deck();
hex_touchscreen_display();
