import dataclasses
import json
from .common import Color
from .ssaevent import SSAEvent
from .ssastyle import SSAStyle
from .formatbase import FormatBase


# We're using Color dataclass
# https://stackoverflow.com/questions/51286748/make-the-python-json-encoder-support-pythons-new-dataclasses
class EnhancedJSONEncoder(json.JSONEncoder):
    def default(self, o):
        if dataclasses.is_dataclass(o):
            return dataclasses.asdict(o)
        return super().default(o)


class JSONFormat(FormatBase):
    """
    Implementation of JSON subtitle pseudo-format (serialized pysubs2 internal representation)

    This is essentially SubStation Alpha as JSON.
    """

    @classmethod
    def guess_format(cls, text):
        """See :meth:`pysubs2.formats.FormatBase.guess_format()`"""
        try:
            json.loads(text)
            return True
        except (json.JSONDecodeError, ValueError):
            return False

    @classmethod
    def from_file(cls, subs, fp, format_, **kwargs):
        """See :meth:`pysubs2.formats.FormatBase.from_file()`"""
        data = json.load(fp)
        
        # Clear existing data
        subs.events.clear()
        subs.styles.clear()
        
        # Load styles
        if "styles" in data:
            for name, style_data in data["styles"].items():
                # Convert color dictionaries back to Color objects
                for color_field in ["primarycolor", "secondarycolor", "tertiarycolor", "outlinecolor", "backcolor"]:
                    if color_field in style_data and isinstance(style_data[color_field], dict):
                        style_data[color_field] = Color(**style_data[color_field])
                
                style = SSAStyle(**style_data)
                subs.styles[name] = style
        
        # Load events
        if "events" in data:
            for event_data in data["events"]:
                event = SSAEvent(**event_data)
                subs.events.append(event)
        
        # Load other attributes
        for attr in ["info", "aegisub_project"]:
            if attr in data:
                setattr(subs, attr, data[attr])

    @classmethod
    def to_file(cls, subs, fp, format_, **kwargs):
        """See :meth:`pysubs2.formats.FormatBase.to_file()`"""
        data = {
            "styles": dict(subs.styles),
            "events": list(subs.events)
        }
        
        # Add other attributes if they exist
        if hasattr(subs, "info"):
            data["info"] = subs.info
        if hasattr(subs, "aegisub_project"):
            data["aegisub_project"] = subs.aegisub_project
        
        json.dump(data, fp, cls=EnhancedJSONEncoder, indent=2)
