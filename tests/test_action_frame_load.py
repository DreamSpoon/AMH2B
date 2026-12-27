# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with blender -b --factory-startup --python-exit-code 1 --python tests/test_action_frame_load.py."""

import pathlib
import sys
import unittest

import addon_utils
import bpy

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
addon_utils.enable("amh2b", default_set=True)

from amh2b.anim_viseme.func import refresh_viseme_actions_presets, viseme_actions_presets


class ActionFrameLoadTests(unittest.TestCase):
    def test_mpfb2_blink_preset_on_synthetic_armature(self):
        bpy.ops.object.armature_add(enter_editmode=True)
        armature = bpy.context.object
        armature.name = "SyntheticMPFB2"
        for index, name in enumerate(("orbicularis03.L", "orbicularis04.L",
                                      "orbicularis03.R", "orbicularis04.R")):
            bone = armature.data.edit_bones.new(name)
            bone.head = (index, 0, 0)
            bone.tail = (index, 0, 1)
        bpy.ops.object.mode_set(mode='OBJECT')
        for bone in armature.pose.bones:
            bone.rotation_mode = 'XYZ'
            if bone.name.endswith('.L'):
                bone.constraints.new('COPY_ROTATION').name = "LidLookCopyRot"
                bone.constraints.new('LIMIT_ROTATION').name = "LidLookLimitRot"

        original_action = bpy.data.actions.new("OriginalAction")
        animation_data = armature.animation_data_create()
        animation_data.action = original_action
        original_slot = None
        if hasattr(original_action, 'slots'):
            original_action.slots.new(id_type='OBJECT', name="OtherUser")
            original_slot = original_action.slots.new(id_type='OBJECT', name=armature.name)
            animation_data.action_slot = original_slot
        armature.pose.bones["orbicularis03.L"].keyframe_insert('location', index=0, frame=10)

        refresh_viseme_actions_presets()
        params = bpy.context.scene.amh2b.viseme
        params.actions_preset = "mpfb2_blink.py"
        params.action_name_prepend = "Regression_"
        params.load_mark_asset = True
        self.assertEqual(bpy.ops.amh2b.action_frame_load_preset(), {'FINISHED'})
        self.assertEqual(animation_data.action, original_action)
        if original_slot is not None:
            self.assertEqual(animation_data.action_slot, original_slot)

        preset = viseme_actions_presets["mpfb2_blink.py"]["data"]["action_frames"]
        for name, frame_data in preset.items():
            with self.subTest(action=name):
                action = bpy.data.actions["Regression_" + name]
                strips = [strip for track in animation_data.nla_tracks for strip in track.strips
                          if strip.action == action and track.mute and track.lock]
                self.assertEqual(len(strips), 1)
                self.assertIsNotNone(action.asset_data)
                if hasattr(action, 'fcurves'):
                    fcurves = action.fcurves
                else:
                    from bpy_extras.anim_utils import action_get_channelbag_for_slot
                    channelbag = action_get_channelbag_for_slot(action, strips[0].action_slot)
                    self.assertIsNotNone(channelbag)
                    fcurves = channelbag.fcurves
                expected = {(path, index): value for path, values in frame_data.items()
                            for index, value in values.items()}
                actual = {(curve.data_path, curve.array_index): curve.evaluate(0) for curve in fcurves}
                self.assertEqual(set(actual), set(expected))
                for key, value in expected.items():
                    self.assertAlmostEqual(actual[key], value, places=6)


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ActionFrameLoadTests))
    sys.exit(0 if result.wasSuccessful() else 1)
