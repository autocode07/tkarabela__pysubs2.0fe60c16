from collections.abc import MutableSequence
import io
from io import open
from itertools import chain
import os.path
import logging
from typing import Optional, List, Dict, Iterable, Any, overload, Iterator

from .common import IntOrFloat
from .formats import autodetect_format, get_format_class, get_format_identifier
from .substation import is_valid_field_content
from .ssaevent import SSAEvent
from .ssastyle import SSAStyle
from .time import make_time, ms_to_str


from collections import OrderedDict
from collections.abc import MutableSequence
import io
from io import open
from itertools import chain
import os.path
import logging
from typing import Optional, List, Dict, Iterable, Any, overload, Iterator

from .common import IntOrFloat
from .formats import autodetect_format, get_format_class, get_format_identifier
from .substation import is_valid_field_content
from .ssaevent import SSAEvent
from .ssastyle import SSAStyle
from .time import make_time, ms_to_str


class SSAFile(MutableSequence):
    """
    Subtitle file in SubStation Alpha format.

    This class has a list-like interface which exposes :attr:`SSAFile.events`,
    list of subtitles in the file::

        subs = SSAFile.load("subtitles.srt")

        for line in subs:
            print(line.text)

        subs.insert(0, SSAEvent(start=0, end=make_time(s=2.5), text="New first subtitle"))

        del subs[0]

    """
    DEFAULT_INFO = {'WrapStyle': '0', 'ScaledBorderAndShadow': 'yes',
        'Collisions': 'Normal'}

    def __init__(self) -> None:
        """Initialize an empty SSAFile"""
        self.events = []
        self.styles = OrderedDict()
        self.info = OrderedDict(self.DEFAULT_INFO)
        self.aegisub_project_metadata = OrderedDict()
        self.fps = None
        self.format = None

    @classmethod
    def load(cls, path: str, encoding: str='utf-8', format_: Optional[str]=
        None, fps: Optional[float]=None, **kwargs) -> 'SSAFile':
        """
        Load subtitle file from given path.

        This method is implemented in terms of :meth:`SSAFile.from_file()`.

        See also:
            Specific formats may implement additional loading options,
            please refer to documentation of the implementation classes
            (eg. :meth:`pysubs2.subrip.SubripFormat.from_file()`)

        Arguments:
            path (str): Path to subtitle file.
            encoding (str): Character encoding of input file.
                Defaults to UTF-8, you may need to change this.
            format_ (str): Optional, forces use of specific parser
                (eg. `"srt"`, `"ass"`). Otherwise, format is detected
                automatically from file contents. This argument should
                be rarely needed.
            fps (float): Framerate for frame-based formats (MicroDVD),
                for other formats this argument is ignored. Framerate might
                be detected from the file, in which case you don't need
                to specify it here (when given, this argument overrides
                autodetection).
            kwargs: Extra options for the reader.

        Returns:
            SSAFile

        Raises:
            IOError
            UnicodeDecodeError
            pysubs2.exceptions.UnknownFPSError
            pysubs2.exceptions.UnknownFormatIdentifierError
            pysubs2.exceptions.FormatAutodetectionError

        Note:
            pysubs2 may autodetect subtitle format and/or framerate. These
            values are set as :attr:`SSAFile.format` and :attr:`SSAFile.fps`
            attributes.

        Example:
            >>> subs1 = pysubs2.load("subrip-subtitles.srt")
            >>> subs2 = pysubs2.load("microdvd-subtitles.sub", fps=23.976)
            >>> subs3 = pysubs2.load("subrip-subtitles-with-fancy-tags.srt", keep_unknown_html_tags=True)

        """
        with open(path, "r", encoding=encoding) as fp:
            return cls.from_file(fp, format_=format_, fps=fps, **kwargs)

    @classmethod
    def from_string(cls, string: str, format_: Optional[str]=None, fps:
        Optional[float]=None, **kwargs) -> 'SSAFile':
        """
        Load subtitle file from string.

        See :meth:`SSAFile.load()` for full description.

        Arguments:
            string (str): Subtitle file in a string. Note that the string must be Unicode (``str``, not ``bytes``).

        Returns:
            SSAFile

        Example:
            >>> text = '''
            ... 1
            ... 00:00:00,000 --> 00:00:05,000
            ... An example SubRip file.
            ... '''
            >>> subs = SSAFile.from_string(text)

        """
        fp = io.StringIO(string)
        return cls.from_file(fp, format_=format_, fps=fps, **kwargs)

    @classmethod
    def from_file(cls, fp: io.TextIOBase, format_: Optional[str]=None, fps:
        Optional[float]=None, **kwargs) -> 'SSAFile':
        """
        Read subtitle file from file object.

        See :meth:`SSAFile.load()` for full description.

        Note:
            This is a low-level method. Usually, one of :meth:`SSAFile.load()`
            or :meth:`SSAFile.from_string()` is preferable.

        Arguments:
            fp (file object): A file object, ie. :class:`io.TextIOBase` instance.
                Note that the file must be opened in text mode (as opposed to binary).

        Returns:
            SSAFile

        """
        if format_ is None:
            # Read file content for format detection
            text = fp.read()
            fp.seek(0)
            format_ = autodetect_format(text)
        
        format_class = get_format_class(format_)
        subs = cls()
        format_class.from_file(subs, fp, fps=fps, **kwargs)
        subs.format = format_
        return subs

    def save(self, path: str, encoding: str='utf-8', format_: Optional[str]
        =None, fps: Optional[float]=None, **kwargs):
        """
        Save subtitle file to given path.

        This method is implemented in terms of :meth:`SSAFile.to_file()`.

        See also:
            Specific formats may implement additional saving options,
            please refer to documentation of the implementation classes
            (eg. :meth:`pysubs2.subrip.SubripFormat.to_file()`)

        Arguments:
            path (str): Path to subtitle file.
            encoding (str): Character encoding of output file.
                Defaults to UTF-8, which should be fine for most purposes.
            format_ (str): Optional, specifies desired subtitle format
                (eg. `"srt"`, `"ass"`). Otherwise, format is detected
                automatically from file extension. Thus, this argument
                is rarely needed.
            fps (float): Framerate for frame-based formats (MicroDVD),
                for other formats this argument is ignored. When omitted,
                :attr:`SSAFile.fps` value is used (ie. the framerate used
                for loading the file, if any). When the :class:`SSAFile`
                wasn't loaded from MicroDVD, or if you wish save it with
                different framerate, use this argument. See also
                :meth:`SSAFile.transform_framerate()` for fixing bad
                frame-based to time-based conversions.
            kwargs: Extra options for the writer.

        Raises:
            IOError
            UnicodeEncodeError
            pysubs2.exceptions.UnknownFPSError
            pysubs2.exceptions.UnknownFormatIdentifierError
            pysubs2.exceptions.UnknownFileExtensionError

        """
        if format_ is None:
            format_ = get_format_identifier(os.path.splitext(path)[1])
        
        if fps is None:
            fps = self.fps
            
        with open(path, "w", encoding=encoding) as fp:
            self.to_file(fp, format_=format_, fps=fps, **kwargs)

    def to_string(self, format_: str, fps: Optional[float]=None, **kwargs
        ) -> str:
        """
        Get subtitle file as a string.

        See :meth:`SSAFile.save()` for full description.

        Returns:
            str

        """
        fp = io.StringIO()
        self.to_file(fp, format_=format_, fps=fps, **kwargs)
        return fp.getvalue()

    def to_file(self, fp: io.TextIOBase, format_: str, fps: Optional[float]
        =None, **kwargs):
        """
        Write subtitle file to file object.

        See :meth:`SSAFile.save()` for full description.

        Note:
            This is a low-level method. Usually, one of :meth:`SSAFile.save()`
            or :meth:`SSAFile.to_string()` is preferable.

        Arguments:
            fp (file object): A file object, ie. :class:`io.TextIOBase` instance.
                Note that the file must be opened in text mode (as opposed to binary).

        """
        if fps is None:
            fps = self.fps
            
        format_class = get_format_class(format_)
        format_class.to_file(self, fp, fps=fps, **kwargs)

    def shift(self, h: IntOrFloat=0, m: IntOrFloat=0, s: IntOrFloat=0, ms:
        IntOrFloat=0, frames: Optional[int]=None, fps: Optional[float]=None):
        """
        Shift all subtitles by constant time amount.

        Shift may be time-based (the default) or frame-based. In the latter
        case, specify both frames and fps. h, m, s, ms will be ignored.

        Arguments:
            h, m, s, ms: Integer or float values, may be positive or negative.
            frames (int): When specified, must be an integer number of frames.
                May be positive or negative. fps must be also specified.
            fps (float): When specified, must be a positive number.

        Raises:
            ValueError: Invalid fps or missing number of frames.

        """
        if frames is not None:
            if fps is None or fps <= 0:
                raise ValueError("fps must be specified and positive when shifting by frames")
            delta = round(frames * 1000 / fps)
        else:
            delta = make_time(h=h, m=m, s=s, ms=ms)
        
        for event in self.events:
            event.start += delta
            event.end += delta

    def transform_framerate(self, in_fps: float, out_fps: float):
        """
        Rescale all timestamps by ratio of in_fps/out_fps.

        Can be used to fix files converted from frame-based to time-based
        with wrongly assumed framerate.

        Arguments:
            in_fps (float)
            out_fps (float)

        Raises:
            ValueError: Non-positive framerate given.

        """
        if in_fps <= 0 or out_fps <= 0:
            raise ValueError("Framerates must be positive")
        
        ratio = in_fps / out_fps
        for event in self.events:
            event.start = round(event.start * ratio)
            event.end = round(event.end * ratio)

    def rename_style(self, old_name: str, new_name: str):
        """
        Rename a style, including references to it.

        Arguments:
            old_name (str): Style to be renamed.
            new_name (str): New name for the style (must be unused).

        Raises:
            KeyError: No style named old_name.
            ValueError: new_name is not a legal name (cannot use commas)
                or new_name is taken.

        """
        if old_name not in self.styles:
            raise KeyError(f"Style '{old_name}' not found")
        
        if "," in new_name:
            raise ValueError("Style name cannot contain commas")
        
        if new_name in self.styles:
            raise ValueError(f"Style '{new_name}' already exists")
        
        # Rename the style
        style = self.styles.pop(old_name)
        self.styles[new_name] = style
        
        # Update references in events
        for event in self.events:
            if event.style == old_name:
                event.style = new_name

    def import_styles(self, subs: 'SSAFile', overwrite: bool=True):
        """
        Merge in styles from other SSAFile.

        Arguments:
            subs (SSAFile): Subtitle file imported from.
            overwrite (bool): On name conflict, use style from the other file
                (default: True).

        """
        for name, style in subs.styles.items():
            if name not in self.styles or overwrite:
                self.styles[name] = style

    def remove_miscellaneous_events(self):
        """
        Remove subtitles which appear to be non-essential (the --clean in CLI)

        Currently, this removes events matching any of these criteria:
        - SSA event type Comment
        - SSA drawing tags
        - Less than two characters of text
        - Duplicated text with identical time interval (only the first event is kept)
        """
        seen = set()
        to_remove = []
        
        for i, event in enumerate(self.events):
            # Check if event should be removed
            if (event.type.lower() == "comment" or
                "\\p1" in event.text or  # SSA drawing tags
                len(event.plaintext) < 2):
                to_remove.append(i)
                continue
            
            # Check for duplicates
            key = (event.start, event.end, event.text)
            if key in seen:
                to_remove.append(i)
            else:
                seen.add(key)
        
        # Remove in reverse order to maintain indices
        for i in reversed(to_remove):
            del self.events[i]

    def get_text_events(self) -> List[SSAEvent]:
        """
        Return list of events excluding SSA comment lines and lines with SSA drawing tags
        """
        return [event for event in self.events 
                if event.type.lower() != "comment" and "\\p1" not in event.text]

    def equals(self, other: 'SSAFile'):
        """
        Equality of two SSAFiles.

        Compares :attr:`SSAFile.info`, :attr:`SSAFile.styles` and :attr:`SSAFile.events`.
        Order of entries in OrderedDicts does not matter. "ScriptType" key in info is
        considered an implementation detail and thus ignored.

        Useful mostly in unit tests. Differences are logged at DEBUG level.

        """
        if not isinstance(other, SSAFile):
            return False
        
        # Compare info (excluding ScriptType)
        info1 = {k: v for k, v in self.info.items() if k != "ScriptType"}
        info2 = {k: v for k, v in other.info.items() if k != "ScriptType"}
        if info1 != info2:
            logging.debug("Info sections differ")
            return False
        
        # Compare styles
        if dict(self.styles) != dict(other.styles):
            logging.debug("Styles differ")
            return False
        
        # Compare events
        if self.events != other.events:
            logging.debug("Events differ")
            return False
        
        return True

    def __repr__(self):
        """String representation of SSAFile"""
        return f"<SSAFile with {len(self.events)} events>"

    def sort(self):
        """Sort subtitles time-wise, in-place."""
        self.events.sort(key=lambda event: (event.start, event.end))

    def __iter__(self) -> Iterator[SSAEvent]:
        """Iterate over events"""
        return iter(self.events)

    @overload
    def __getitem__(self, item: int) -> SSAEvent:
        """Get single event by index"""
        pass

    @overload
    def __getitem__(self, s: slice) -> List[SSAEvent]:
        """Get slice of events"""
        pass

    def __getitem__(self, item):
        """Get event(s) by index or slice"""
        return self.events[item]

    @overload
    def __setitem__(self, key: int, value: SSAEvent):
        """Set single event by index"""
        pass

    @overload
    def __setitem__(self, keys: slice, values: Iterable[SSAEvent]):
        """Set slice of events"""
        pass

    def __setitem__(self, key, value):
        """Set event(s) by index or slice"""
        self.events[key] = value

    @overload
    def __delitem__(self, key: int):
        """Delete single event by index"""
        pass

    @overload
    def __delitem__(self, s: slice):
        """Delete slice of events"""
        pass

    def __delitem__(self, key):
        """Delete event(s) by index or slice"""
        del self.events[key]

    def __len__(self):
        """Return number of events"""
        return len(self.events)

    def insert(self, index: int, value: SSAEvent):
        """Insert event at given index"""
        self.events.insert(index, value)
