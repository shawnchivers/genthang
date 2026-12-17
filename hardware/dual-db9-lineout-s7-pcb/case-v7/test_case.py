"""S7 screw fit, access, ventilation and exported print regressions."""
import copy
import hashlib
import json
import math
import unittest
import zipfile

import build_case as cad


class S7CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base, cls.cover = cad.build_case()
        cls.report = cad.fit_report(cls.base, cls.cover)

    def test_native_board_and_nominal_assembly_fit(self):
        cad.cradle.native_board()
        cad.require_valid(self.report)
        self.assertEqual(len(self.report['PCB_support_contacts']), 4)
        self.assertEqual(len(self.report['plug_collisions_mm3']), 5)
        shifted = cad.electronics()['pcb'].translate((1.1, 0, 0))
        self.assertGreater(cad.overlap(self.base, shifted), 0.1)

    def test_mouths_clear_plugs_and_support_connector_forces(self):
        for ref, (cx, _) in cad.cradle.DB9.items():
            self.assertEqual(cad.overlap(self.base, cad.plugs()[ref]), 0)
            self.assertEqual(cad.overlap(self.cover, cad.plugs()[ref]), 0)
            flange = cad.box(cx - 15.405, cx + 15.405, -0.4, 0.6,
                             cad.PCB_TOP, cad.PCB_TOP + 12.55)
            self.assertGreater(cad.overlap(cad.compound((self.base, self.cover)), flange), 0.1)
        self.assertAlmostEqual(self.report['neighboring_DB9_boot_gap_mm'], 2)

    def test_db9_shield_seats_replace_internal_caps_and_stop_flange_pullout(self):
        shells = cad.compound((self.base, self.cover))
        for ref in ('J1', 'J2'):
            connector = cad.electronics()[ref]
            self.assertEqual(cad.overlap(shells, connector), 0)
            self.assertGreater(cad.overlap(shells, connector.translate((0, -0.3, 0))), 1)
            cx, _ = cad.cradle.DB9[ref]
            self.assertEqual(cad.overlap(shells, cad.box(
                cx - 13, cx + 13, 1, 15.1, cad.PCB_TOP + 12.85, 30)), 0)
            # Solid shoulders above and below the shell, not the former open slots.
            for dx in (-9.7, 9.7):
                for z in (cad.DB9_Z - 2.0, cad.DB9_Z + 2.0):
                    probe = cad.box(cx + dx - 0.1, cx + dx + 0.1,
                                    -1.2, -0.4, z - 0.1, z + 0.1)
                    self.assertAlmostEqual(cad.overlap(shells, probe), probe.Volume(), places=4)

    def test_flared_shield_clears_front_wall_and_vertical_cover_path(self):
        for cx in (17.0, 51.0):
            # Independent envelope also covers a reversed trapezoid and flared edges.
            shield = cad.box(cx - 9.2, cx + 9.2, -6, 0,
                             cad.DB9_Z - 4.4, cad.DB9_Z + 4.4)
            for lift in (0, 0.25, 0.5, 1, 2, 4, 6):
                with self.subTest(port=cx, lift=lift):
                    self.assertEqual(cad.overlap(
                        self.cover.translate((0, 0, lift)), shield), 0)
                    self.assertEqual(cad.overlap(
                        self.base, shield.translate((0, 0, lift))), 0)

    def test_maximum_shield_cannot_bind_midway_through_assembly(self):
        for field in ('maximum_shield_cover_lift_collisions_mm3',
                      'maximum_shield_board_drop_collisions_mm3'):
            self.assertTrue(all(v == 0 for v in self.report['DB9_shield_seats'][field].values()))
        blocked = copy.deepcopy(self.report)
        blocked['DB9_shield_seats']['maximum_shield_cover_lift_collisions_mm3']['J1/2.5'] = 0.1
        with self.assertRaisesRegex(ValueError, 'shield binds'):
            cad.require_valid(blocked)

    def test_connectors_and_pcb_edge_are_supported_in_every_direction(self):
        seats = self.report['DB9_shield_seats']
        self.assertTrue(all(v > cad.EPS for v in seats['connector_shift_contacts_mm3'].values()))
        self.assertLessEqual(seats['post_radial_play_worst_case_mm'], 0.35)
        self.assertGreater(seats['edge_rib']['PCB_underside_contact_mm3'], 1)
        self.assertEqual(seats['edge_rib']['solder_tail_collision_mm3'], 0)
        self.assertEqual(cad.overlap(self.base, cad.electronics()['pcb']), 0)
        report = copy.deepcopy(self.report)
        report['DB9_shield_seats']['connector_shift_contacts_mm3']['J1/down'] = 0
        with self.assertRaisesRegex(ValueError, 'edge rib'):
            cad.require_valid(report)

    def test_adhesive_feet_have_flat_lands_cover_screw_recesses_and_clear_heads(self):
        for (x, y), (sx, sy) in zip(cad.FOOT_CENTRES, cad.CASE_HOLES):
            with self.subTest(foot=(x, y)):
                self.assertLessEqual(
                    math.hypot(x - sx, y - sy) + cad.CASE_HEAD_RECESS_D / 2,
                    cad.FOOT_D / 2)
                land = cad.cyl(x, y, 0, 0.1, cad.FOOT_D)
                expected = math.pi * ((cad.FOOT_D / 2) ** 2
                                      - (cad.CASE_HEAD_RECESS_D / 2) ** 2) * 0.1
                self.assertAlmostEqual(cad.overlap(self.base, land), expected, places=4)
                foot = cad.cyl(x, y, -cad.FOOT_H, 0, cad.FOOT_D)
                self.assertEqual(cad.overlap(foot, cad.compound(
                    (*cad.fasteners().values(), self.base))), 0)

    def test_both_raised_rear_text_lines_are_attached_and_clear_audio(self):
        text = cad.rear_branding()
        self.assertAlmostEqual(cad.overlap(self.cover, text), text.Volume(), places=4)
        for low, high in ((22, 29), (18, 22)):
            self.assertGreater(cad.overlap(self.cover, cad.box(
                5, 63, 65.05, 65.35, low, high)), 1)
        self.assertEqual(cad.overlap(text, cad.plugs()['audio']), 0)

    def test_locating_lips_register_both_axes_and_release_vertically(self):
        for lip in cad.locating_lips():
            self.assertAlmostEqual(cad.overlap(self.base, lip), lip.Volume(), places=4)
        for dx, dy in ((0.2, 0), (-0.2, 0), (0, 0.2), (0, -0.2)):
            self.assertEqual(cad.overlap(
                self.base, self.cover.translate((dx, dy, 0))), 0)
        for dx, dy in ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5)):
            self.assertGreater(cad.overlap(
                self.base, self.cover.translate((dx, dy, 0))), cad.EPS)
        for lift in (0, 0.1, 0.3, 0.6, 1, 1.5, 2, 2.4, 4):
            self.assertEqual(cad.overlap(
                self.base, self.cover.translate((0, 0, lift))), 0)
        blocked = copy.deepcopy(self.report)
        blocked['locating_lip']['receiver_obstruction_mm3'][0] = 1
        with self.assertRaisesRegex(ValueError, 'Locating lip'):
            cad.require_valid(blocked)

    def test_db9_mounting_posts_clear_walls_and_cover_removal(self):
        # Ckmtw-DMR-0002: 24.99 +/-0.3 pitch, 4.75 +/-0.1 across flats,
        # 4.80 +/-0.1 projection. A cylinder bounds every hex orientation.
        radius = (4.75 + 0.1) / math.sqrt(3)
        for cx in (17.0, 51.0):
            for side in (-1, 1):
                for pitch_error in (-0.15, 0, 0.15):
                    post = cad.cq.Solid.makeCylinder(
                        radius + 0.15, 4.9,
                        cad.cq.Vector(cx + side * 24.99 / 2 + pitch_error, 0, cad.DB9_Z),
                        cad.cq.Vector(0, -1, 0))
                    self.assertLessEqual(cad.overlap(self.base, post), cad.EPS)
                    for lift in (0, 0.25, 0.5, 1, 2, 4, 8):
                        with self.subTest(port=cx, side=side, pitch_error=pitch_error, lift=lift):
                            self.assertLessEqual(
                                cad.overlap(self.cover.translate((0, 0, lift)), post), cad.EPS)

    def test_missing_or_blocked_mounting_post_cannot_pass_fit_check(self):
        post_keys = set(cad.db9_mounting_posts())
        self.assertEqual(len(post_keys), 4)
        self.assertTrue(post_keys.issubset(cad.electronics()))
        report = copy.deepcopy(self.report)
        report['component_collisions_mm3'].pop('J1_mounting_post_left')
        with self.assertRaisesRegex(ValueError, 'mounting posts'):
            cad.require_valid(report)
        report = copy.deepcopy(self.report)
        posts = report['DB9_mounting_posts']['clearance_envelope_collisions_mm3']
        posts['J2_mounting_post_right'] = 1.0
        with self.assertRaisesRegex(ValueError, 'mounting posts'):
            cad.require_valid(report)

    def test_oversized_plug_cannot_pass_as_a_fit(self):
        wrong = cad.box(17 - 18, 17 + 18, -40, cad.PLUG_FACE,
                        cad.DB9_Z - 10, cad.DB9_Z + 10)
        report = copy.deepcopy(self.report)
        report['plug_collisions_mm3']['J1'] = cad.overlap(
            cad.compound((self.base, self.cover)), wrong)
        self.assertGreater(report['plug_collisions_mm3']['J1'], 0.1)
        with self.assertRaisesRegex(ValueError, 'plug_collisions'):
            cad.require_valid(report)

    def test_screws_engage_blind_pilots_without_nuts_or_interference(self):
        screws = self.report['screws']
        self.assertEqual(screws['PCB_size'], 'M2.5 x 6')
        self.assertEqual(screws['case_size'], 'M3 x 16')
        self.assertFalse(screws['nuts_or_inserts'])
        self.assertAlmostEqual(screws['PCB_thread_engagement_mm'], 4.4)
        self.assertAlmostEqual(screws['case_thread_engagement_mm'], 8.3)
        for field in ('electronics_collisions_mm3', 'PCB_head_cover_collisions_mm3',
                      'PCB_driver_access_collisions_mm3',
                      'case_screw_base_collisions_mm3', 'driver_access_collisions_mm3'):
            self.assertTrue(all(v == 0 for v in screws[field].values()), field)
        for field in ('PCB_tip_clearance_mm', 'case_tip_clearance_mm'):
            report = copy.deepcopy(self.report)
            report['screws'][field] = -0.1
            with self.assertRaisesRegex(ValueError, 'tip clearance'):
                cad.require_valid(report)
        report = copy.deepcopy(self.report)
        report['screws']['driver_access_collisions_mm3']['0'] = 1
        with self.assertRaisesRegex(ValueError, 'blocked access'):
            cad.require_valid(report)

    def test_actual_screw_holes_are_open_and_blind(self):
        for x, by in cad.cradle.HOLES.values():
            y = 60 - by
            self.assertEqual(cad.overlap(self.base, cad.cyl(
                x, y, cad.BOARD_PILOT_BOTTOM + 0.01, cad.PCB_BOTTOM + 0.1,
                cad.BOARD_PILOT_D - 0.02)), 0)
            self.assertGreater(cad.overlap(self.base, cad.cyl(
                x, y, cad.BOARD_PILOT_BOTTOM - 0.2, cad.BOARD_PILOT_BOTTOM - 0.01,
                cad.BOARD_PILOT_D)), 0.1)
        for x, y in cad.CASE_HOLES:
            self.assertEqual(cad.overlap(self.cover, cad.cyl(
                x, y, cad.COVER_BOTTOM - 0.1, cad.CASE_PILOT_TOP - 0.01,
                cad.CASE_PILOT_D - 0.02)), 0)
            self.assertGreater(cad.overlap(self.cover, cad.cyl(
                x, y, cad.CASE_PILOT_TOP + 0.01, cad.CASE_PILOT_TOP + 0.2,
                cad.CASE_PILOT_D)), 0.1)

    def test_ventilation_is_open_not_cosmetic(self):
        air = self.report['airflow']
        self.assertGreaterEqual(air['roof_open_percent'], 30)
        self.assertGreaterEqual(air['roof_open_area_mm2'], 1200)
        self.assertEqual(air['roof_openings'], 18)
        self.assertGreaterEqual(air['minimum_roof_vent_web_mm'], 2)
        for vent in cad.top_vents():
            self.assertEqual(cad.overlap(self.cover, vent), 0)
        report = copy.deepcopy(self.report)
        report['airflow']['roof_obstruction_mm3'] = 1
        with self.assertRaisesRegex(ValueError, 'ventilation'):
            cad.require_valid(report)
        self.assertTrue(all(v > 1 for v in
                            air['side_port_roof_land_collisions_mm3'].values()))
        report = copy.deepcopy(self.report)
        report['airflow']['side_port_roof_land_collisions_mm3']['HDMI'] = 0
        with self.assertRaisesRegex(ValueError, 'roof perimeter'):
            cad.require_valid(report)

    def test_exported_solids_meshes_and_print_bed_faces(self):
        report = copy.deepcopy(self.report)
        report['print_meshes'] = {}
        test_base, test_cover = cad.coupons(self.base, self.cover)
        shapes = {'base': self.base, 'cover': cad.for_print(self.cover),
                  'screw-test-base': test_base, 'screw-test-cover': cad.for_print(test_cover)}
        for name, source in shapes.items():
            mesh = cad.mesh_report(cad.HERE / f'{cad.NAME}-{name}.stl',
                                   lettering_copies=int(name == 'cover'))
            report['print_meshes'][name] = mesh
            self.assertLess(max(mesh['size_mm'][:2]), 100)
            reimported = cad.cq.importers.importStep(
                str(cad.HERE / f'{cad.NAME}-{name}.step')).val()
            self.assertTrue(reimported.isValid())
            self.assertEqual(len(reimported.Solids()), 1)
            # Default non-adaptive integration drifts on the trimmed mouth surfaces.
            self.assertAlmostEqual(reimported.Volume(tol=1e-8), source.Volume(tol=1e-8),
                                   delta=0.001)
            self.assertAlmostEqual(mesh['volume_cm3'], source.Volume() / 1000, delta=0.01)
        cad.require_valid(report)

    def test_release_files_match_source_and_package_checksums(self):
        report = json.loads((cad.HERE / 'fit-report.json').read_text())
        self.assertEqual(report['input_sha256'], cad.input_hashes())
        self.assertFalse(report['physical_fit_tested'])
        self.assertFalse(report['thermal_tested'])
        self.assertFalse(report['screw_fit_tested'])
        self.assertEqual(report['revision'], 'S7-BIO-7-DB9-SHIELD-CLEARANCE')
        cad.require_valid(report)
        with zipfile.ZipFile(cad.HERE / f'{cad.NAME}-print-pack.zip') as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn(f'{cad.NAME}-4-cases-256mm.stl', archive.namelist())
            for row in archive.read('SHA256SUMS').decode().splitlines():
                digest, name = row.split('  ', 1)
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest)
                self.assertEqual(hashlib.sha256((cad.HERE / name).read_bytes()).hexdigest(), digest)

    def test_256mm_plate_has_four_matching_sets_with_safe_spacing(self):
        plate = cad.batch_plate_report(cad.HERE / f'{cad.NAME}-4-cases-256mm.stl')
        report = copy.deepcopy(self.report)
        report['batch_plate_256mm'] = plate
        cad.require_valid(report)
        self.assertLessEqual(plate['mesh']['size_mm'][0], 246)
        self.assertLessEqual(plate['mesh']['size_mm'][1], 246)
        self.assertEqual(plate['counts'], {'base': 4, 'cover': 4})
        self.assertEqual(plate['minimum_xy_gap_mm'], 3)
        self.assertGreaterEqual(plate['minimum_xy_edge_margin_mm'], 5)
        for part in plate['parts']:
            self.assertAlmostEqual(part['bounds_mm'][0][2], 0, places=3)
        report['batch_plate_256mm']['minimum_xy_gap_mm'] = 0
        with self.assertRaisesRegex(ValueError, 'batch plate'):
            cad.require_valid(report)
        report['batch_plate_256mm'] = copy.deepcopy(plate)
        report['batch_plate_256mm']['counts']['cover'] = 3
        with self.assertRaisesRegex(ValueError, 'batch plate'):
            cad.require_valid(report)


if __name__ == '__main__':
    unittest.main()
