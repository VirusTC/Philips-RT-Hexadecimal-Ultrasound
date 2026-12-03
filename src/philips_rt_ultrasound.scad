// Philips-RT Hexadecimal Ultrasound Transducer & Cart Compute Bay CAD
// Copyright (c) 2026 Revolutionary Technology Company. All rights reserved.

include <us_site_overrides.scad>;

$fn = 64;

module acoustic_lens_and_array() {
    // Silicone RTV acoustic matching lens (curved elevation focus)
    color([0.18, 0.22, 0.28])
    translate([0, 0, 2.0])
        scale([1.0, 1.0, 0.35])
        hull() {
            translate([-aperture_w_mm/2, -elevation_h_mm/2, 0]) sphere(r=2.5);
            translate([ aperture_w_mm/2, -elevation_h_mm/2, 0]) sphere(r=2.5);
            translate([-aperture_w_mm/2,  elevation_h_mm/2, 0]) sphere(r=2.5);
            translate([ aperture_w_mm/2,  elevation_h_mm/2, 0]) sphere(r=2.5);
        }

    // Piezoelectric element array & tungsten-epoxy backing block
    color([0.75, 0.65, 0.25])
    translate([-aperture_w_mm/2, -elevation_h_mm/2, -4.0])
        cube([aperture_w_mm, elevation_h_mm, 4.0]);

    // 16-state Hexadecimal AFE micro-interposer board inside probe head
    color([0.05, 0.35, 0.20])
    translate([-(aperture_w_mm + 4)/2, -(elevation_h_mm + 4)/2, -10.0])
        cube([aperture_w_mm + 4, elevation_h_mm + 4, 2.0]);
}

module philips_ergonomic_probe_shell() {
    // Philips-styled clinical white/slate ergonomic grip & strain relief
    color([0.93, 0.94, 0.96])
    difference() {
        hull() {
            translate([0, 0, -2.0])
                cube([aperture_w_mm + 8, elevation_h_mm + 8, 4.0], center=true);
            translate([0, 0, -45.0])
                scale([1.35, 0.85, 1.0])
                cylinder(h=30.0, r=14.0, center=true);
            translate([0, 0, -85.0])
                cylinder(h=18.0, r=8.5, center=true);
        }
        // Internal cavity for AFE board & micro-coax bundle
        translate([0, 0, -40.0])
            cylinder(h=82.0, r=6.5, center=true);
    }

    // Flexible strain-relief boot
    color([0.20, 0.25, 0.32])
    translate([0, 0, -110.0])
        cylinder(h=32.0, r1=5.2, r2=7.8, center=true);
}

module cart_embedded_nvidia_bay() {
    // Chassis compute sled housing the embedded NVIDIA GPU + RT 3D Vapor Chamber
    translate([95.0, 0, -50.0]) {
        color([0.15, 0.17, 0.20])
        difference() {
            cube([60.0, 140.0, 110.0], center=true);
            translate([4.0, 0, 0])
                cube([56.0, 132.0, 102.0], center=true);
        }
        // Embedded NVIDIA RTX / Jetson AGX Compute Module
        color([0.10, 0.45, 0.15])
        translate([-10.0, 0, 0])
            cube([4.0, 120.0, 90.0], center=true);

        // RT 3D Vapor Chamber Thermal Armor
        color([0.78, 0.45, 0.25])
        translate([2.0, 0, 0])
            cube([14.0, 115.0, 85.0], center=true);
    }
}

// Render complete assembly
acoustic_lens_and_array();
philips_ergonomic_probe_shell();
cart_embedded_nvidia_bay();
