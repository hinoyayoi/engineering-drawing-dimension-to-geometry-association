"""验证参数说明识别。Verify parameter-note detection."""

import unittest

from drawing_association.slicing.text_assignment import is_parameter_note


class TextAssignmentTest(unittest.TestCase):
    def test_parameter_note_detection(self):
        """确认多赋值文本被识别为参数说明。Check that multi-assignment text is a parameter note."""
        self.assertTrue(is_parameter_note("a=56mm, b=28mm, c=35°, d=5mm"))
        self.assertTrue(is_parameter_note("R=12 d=5"))

    def test_dimension_text_is_not_parameter_note(self):
        """确认普通尺寸文字不误判为参数说明。Check that ordinary dimension text is not a parameter note."""
        self.assertFalse(is_parameter_note("52"))
        self.assertFalse(is_parameter_note("2xØ5"))
        self.assertFalse(is_parameter_note("A-A"))


if __name__ == "__main__":
    unittest.main()
