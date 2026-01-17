from collections.abc import Callable
from typing import Union, Optional, Literal
import math
from datetime import datetime, timedelta
import re
import colorsys
import pygame

morphic_version = '2025-September-15-py' # copy of original, yes, but for now im aiming for accuracy
modules = {} # keep track of additional loaded modules

number = Union[int | float]

def is_string(target):
    return isinstance(target, str)

def radians(degrees):
    return degrees * math.pi / 180;

def degrees(radians):
    return radians * 180 / math.pi;

# Animations ###############################################################
class Animation:
    """
    Animations handle gradual transitions between one state and another over a
    period of time. Transition effects can be specified using easing functions.
    An easing function maps a fraction of the transition time to a fraction of
    the state delta. This way accelerating / decelerating and bouncing sliding
    effects can be accomplished.

    Animations are generic and not limited to motion, i.e. they can also handle
    other transitions such as color changes, transparency fadings, growing,
    shrinking, turning etc.

    Animations need to be stepped by a scheduler, e. g. an interval function.
    In Morphic the preferred way to run an animation is to register it with
    the World by adding it to the World's animation queue. The World steps each
    registered animation once per display cycle independently of the Morphic
    stepping mechanism.

    For an example how to use animations look at how the Morph's methods

        glideTo()
        fadeTo()

    and

        slideBackTo()

    are implemented.
    """

    EASINGS: dict = {
        # dictionary of a few pre-defined easing functions used to transition
        # two states

        # ease both in and out:
        "linear": lambda t: t,
        "sinusoidal": lambda t: 1 - math.cos(radians(t * 90)),
        "quadratic": lambda t: 2 * t * t if t < 0.5 else ((4 - (2 * t)) * t) - 1,
        "cubic": (lambda t:
            4 * t * t * t if t < 0.5
                else ((t - 1) * ((2 * t) - 2) * ((2 * t) - 2)) + 1
        ),
        "elastic": (lambda t:
            (0.01 + 0.01 / (t - 0.5)) * math.sin(50 * (t - 0.5)) if 
                (t - 0.5) < 0 else
                    (0.02 - 0.01 / (t - 0.5)) * math.sin(50 * (t - 0.5)) + 1
        ),

        # ease in only:
        "sine_in": lambda t: 1 - math.sin(radians(90 + (t * 90))),
        "quad_in": lambda t: t * t,
        "cubic_in": lambda t: t * t * t,
        "elastic_in": lambda t: (0.04 - 0.04 / t) * math.sin(25 * t) + 1,

        # ease out only:
        "sine_out": lambda t: math.sin(radians(t * 90)),
        "quad_out": lambda t: t * (2 - t),
        "elastic_out": lambda t: 0.04 * t / (t - 1) * math.sin(25 * (t - 1))
    }

    # Animation instance creation:

    def __init__(self, setter: Callable, getter: Callable, 
                 delta: Optional[number], duration: Optional[number],
                 easing: Union[str, Callable, None], onComplete: Optional[Callable] = None) -> None:
        
        self.setter = setter
        self.getter = getter
        self.delta = delta if delta is not None else 0
        self.duration = duration if duration is not None else 0
        
        if isinstance(easing, str):
            self.easing = Animation.EASINGS.get(easing, Animation.EASINGS["sinusoidal"])
        elif easing is None:
            self.easing = Animation.EASINGS["sinusoidal"]
        else:
            self.easing = easing

        self.onComplete = onComplete
        self.endTime = None
        self.destination = None
        self.isActive = False
        self.start()

    def start(self) -> None:
        # (re-) activate the animation, e.g. if is has previously completed,
        # make sure to plug it into something that repeatedly triggers step(),
        # e.g. the World's animations queue
        self.endTime = datetime.now() + timedelta(milliseconds=self.duration)
        self.destination = self.getter(self) + self.delta;
        self.isActive = True

    def step(self) -> None:
        if not self.isActive: return
        if self.endTime is None: return

        now = datetime.now()
        if now > self.endTime:
            self.setter(self.destination)
            self.isActive = False
            if self.onComplete: self.onComplete()
        else:
            self.setter(
                self.destination -
                    (self.delta * self.easing((self.endTime - now).total_seconds() / 1000 / self.duration))
            )

# Colors ###############################################################
class Color:

    # Color instance creation:

    def __init__(self, r: float = 0, g: float = 0, b: float = 0, a: float = 1) -> None:
        self.r = r
        self.g = g
        self.b = b
        self.a = a

    # Color string representation: e.g. 'rgba(255,165,0,1)'

    def to_string(self) -> str:
        return f"rgba({self.r}, {self.g}, {self.b}, {self.a})"
    
    def to_rgb_string(self) -> str:
        return f"rgb({self.r}, {self.g}, {self.b})"

    def __str__(self) -> str:
        return self.to_string()
    
    @staticmethod
    def from_string(string: str) -> "Color":
        components = re.split(r"[\(),]", string)
        channels = (components[1:5] 
            if string.startswith("rgba") else components[0:4])
        
        return Color(*map(int, channels))
    
    # Color copying:
    def copy(self) -> "Color":
        return Color(
            self.r, self.g, self.b, self.a
        )
        
    # Color comparison:
    def eq(self, other: "Color", observe_alpha = False) -> bool:
        """=="""
        return (isinstance(other, Color) and
            self.r == other.r and
            self.g == other.g and
            self.b == other.b and
            (self.a == other.a if observe_alpha else True))

    def __eq__(self, other) -> bool:
        if isinstance(other, Color):
            return self.eq(other)
    
        return NotImplemented

    def is_close_to(self, other: "Color", observe_alpha = False, tolerance = 10) -> bool:
        """
        experimental - answer whether a color is "close" to another one by
        a given percentage. tolerance is the percentage by which each color
        channel may diverge, alpha needs to be the exact same unless ignored
        """
        thres = 2.55 * tolerance

        def dist(a, b):
            diff = a - b
            return 255 + diff if diff < 0 else diff
        
        return (isinstance(other, Color) and
                dist(self.r, other.r) < thres and
                dist(self.g, other.g) < thres and
                dist(self.b, other.b) < thres and
                (self.a == other.a if observe_alpha else True))

    # Color conversion (hsv):
    def hsv(self) -> tuple[float, float, float]:
        """ignores alpha"""
        rr = self.r / 255
        gg = self.g / 255
        bb = self.b / 255
        h, s, v = colorsys.rgb_to_hsv(rr, gg, bb)
        return h, s, v

    def set_hsv(self, h: float, s: float, v: float) -> None:
        """ignores alpha, h, s and v are to be within [0, 1]"""
        rr, gg, bb = colorsys.hsv_to_rgb(h, s, v)
        self.r = rr * 255
        self.g = gg * 255
        self.b = bb * 255
    
    # Color conversion (hsl):
    def hsl(self) -> tuple[float, float, float]:
        """ignores alpha"""
        rr = self.r / 255
        gg = self.g / 255
        bb = self.b / 255
        h, l, s = colorsys.rgb_to_hls(rr, gg, bb)
        return h, s, l

    def set_hsl(self, h: float, s: float, l: float) -> None:
        """ignores alpha, h, s and l are to be within [0, 1]"""
        rr, gg, bb = colorsys.hls_to_rgb(h, l, s)
        self.r = rr * 255
        self.g = gg * 255
        self.b = bb * 255

    # Color mixing:
    def mixed(self, proportion: float, other: "Color") -> "Color":
        """answer a copy of this color mixed with another color, ignore alpha"""
        frac1 = min(max(proportion, 0), 1)
        frac2 = 1 - frac1

        return Color(
            self.r * frac1 + other.r * frac2,
            self.g * frac1 + other.g * frac2,
            self.b * frac1 + other.b * frac2
        )
    
    def darker(self, percent: Optional[float]) -> "Color":
        """return an rgb-interpolated darker copy of me, ignore alpha"""
        fract = 0.8333
        if percent is not None:
            fract = (100 - percent) / 100
        
        return self.mixed(fract, BLACK)
    
    def lighter(self, percent: Optional[float]) -> "Color":
        """return an rgb-interpolated lighter copy of me, ignore alpha"""
        fract = 0.8333
        if percent is not None:
            fract = (100 - percent) / 100
        
        return self.mixed(fract, WHITE)
    
    def dansDarker(self) -> "Color":
        """return an hsv-interpolated darker copy of me, ignore alpha"""
        hsv = self.hsv()
        result = Color()
        vv = max(hsv[2] - 0.16, 0)

        result.set_hsv(hsv[0], hsv[1], vv)
        return result
    
    def inverted(self) -> "Color":
        return Color(
            255 - self.r,
            255 - self.g,
            255 - self.b
        )
    
    def solid(self) -> "Color":
        return Color(
            self.r,
            self.g,
            self.b
        )
    
    def to_pygame(self) -> pygame.color.Color:
        return pygame.color.Color(
            int(self.r),
            int(self.g),
            int(self.b),
            int(self.a * 255)
        )
    
    @staticmethod
    def from_pygame(color: pygame.color.Color) -> "Color":
        return Color(
            color.r,
            color.g,
            color.b,
            color.a / 255
        )

# Points ###############################################################
class Point:
    # Point instance creation:

    def __init__(self, x: float = 0, y: float = 0) -> None:
        self.x = x
        self.y = y

    # Point string represnetation: e.g. '12@68'

    def to_string(self) -> str:
        return f"{self.x}@{self.y}"
    
    def __str__(self) -> str:
        return self.to_string()
    
    # Point copying:

    def copy(self) -> "Point":
        return Point(self.x, self.y)

    # Point comparison:

    def __eq__(self, other) -> bool:
        if isinstance(other, Point):
            return self.x < other.x and self.y < other.y
        return NotImplemented

    def __lt__(self, other) -> bool:
        if isinstance(other, Point):
            return self.x < other.x and self.y < other.y
        return NotImplemented

    def __gt__(self, other) -> bool:
        if isinstance(other, Point):
            return self.x > other.x and self.y > other.y
        return NotImplemented

    def __ge__(self, other) -> bool:
        if isinstance(other, Point):
            return self.x >= other.x and self.y >= other.y
        return NotImplemented

    def __le__(self, other) -> bool:
        if isinstance(other, Point):
            return self.x <= other.x and self.y <= other.y
        return NotImplemented
    
    def max(self, point: "Point") -> "Point":
        return Point(max(self.x, point.x),
            max(self.y, point.y))

    def min(self, point: "Point") -> "Point":
        return Point(min(self.x, point.x),
            min(self.y, point.y))
    
    # Point conversion:
    def round(self) -> "Point":
        return Point(round(self.x), round(self.y))

    def abs(self) -> "Point":
        return Point(abs(self.x), abs(self.y))
    
    def neg(self) -> "Point":
        return Point(-self.x, -self.y)
    
    def mirror(self) -> "Point":
        return Point(self.y, self.x)
    
    def floor(self) -> "Point":
        return Point(
            max(math.floor(self.x), 0),
            max(math.floor(self.y), 0)
        )

    def ceil(self) -> "Point":
        return Point(
            math.ceil(self.x),
            math.ceil(self.y)
        )
    
    # Point arithmetic
    def __add__(self, other) -> "Point":
        if isinstance(other, Point):
            return Point(self.x + other.x, self.y + other.y)
        elif isinstance(other, int) or isinstance(other, float):
            return Point(self.x + other, self.y + other)
        else:
            return NotImplemented
            
    def __sub__(self, other) -> "Point":
        if isinstance(other, Point):
            return Point(self.x - other.x, self.y - other.y)
        elif isinstance(other, int) or isinstance(other, float):
            return Point(self.x - other, self.y - other)
        else:
            return NotImplemented
        
    def __mul__(self, other) -> "Point":
        if isinstance(other, Point):
            return Point(self.x * other.x, self.y * other.y)
        elif isinstance(other, int) or isinstance(other, float):
            return Point(self.x * other, self.y * other)
        else:
            return NotImplemented
            
    def __truediv__(self, other) -> "Point":
        if isinstance(other, Point):
            return Point(math.floor(self.x / other.x), math.floor(self.y / other.y))
        elif isinstance(other, int) or isinstance(other, float):
            return Point(math.floor(self.x / other), math.floor(self.y / other))
        else:
            return NotImplemented
            
    def __floordiv__(self, other) -> "Point":
        if isinstance(other, Point):
            return Point(math.floor(self.x / other.x), math.floor(self.y / other.y))
        elif isinstance(other, int) or isinstance(other, float):
            return Point(math.floor(self.x / other), math.floor(self.y / other))
        else:
            return NotImplemented
    
    # Point polar coordinates:
    def r(self) -> float:
        t = self * self
        return math.sqrt(t.x + t.y)
    
    def degrees(self) -> float:
        """
        answer the angle I make with origin in degrees.
        Right is 0, down is 90
        """
        if self.x == 0:
            if self.y >= 0:
                return 90
            return 270
        
        tan = self.y / self.x
        theta = math.atan(tan)
        if (self.x >= 0):
            if (self.y >= 0):
                return degrees(theta)
            return 360 + (degrees(theta))
        return 180 + degrees(theta)

    def theta(self) -> float:
        """
        answer the angle I make with origin in radians.
        Right is 0, down is 90
        """
        if self.x == 0:
            if self.y >= 0:
                return radians(90)
            return radians(270)
        
        tan = self.y / self.x
        theta = math.atan(tan)
        if (self.x >= 0):
            if (self.y >= 0):
                return theta
            return radians(360) + theta
        return radians(180) + theta
    
    # Point functions:

    def cross_product(self, other: "Point") -> "Point":
        return self * other.mirror()
    
    def distanceTo(self, other: "Point") -> float:
        return (other - self).r()
    
    def rotate(self, direction: Literal["right", "left", "pi"], center: "Point") -> "Point":
        # direction must be 'right', 'left' or 'pi'
        offset = self - center
        if direction == 'right':
            return Point(-offset.y, offset.y) + center
        elif direction == 'left':
            return Point(offset.y, -offset.y) + center
        
        # direction == 'pi'
        return center - offset

    def flip(self, direction: Literal["vertical", "horizontal"], center: "Point") -> "Point":
        # direction must be 'vertical' or 'horizontal'
        if direction == 'vertical':
            return Point(self.x, center.y * 2 - self.y)
        
        # direction == 'horizontal'
        return Point(center.x * 2 - self.x, self.y)
    
    def distance_angle(self, dist: float, angle: float):
        deg = angle
        x = 0
        y = 0

        if deg > 270:
            deg = deg - 360
        elif deg < -270:
            deg = deg + 360

        if -90 <= deg and deg <= 90:
            x = math.sin(radians(deg)) * dist
            y = math.sqrt((dist ** 2) - (x ** 2))
            return Point(x + self.x, self.y - y)
    
        x = math.sin(radians(180 - deg)) * dist
        y = math.sqrt((dist ** 2) - (x ** 2))
        return Point(x + self.x, self.y + y)
    
    # Point transforming:

    def scale_by(self, point: "Point") -> "Point":
        return self * point
    
    def translate_by(self, point: "Point") -> "Point":
        return self + point
    
    def rotate_by(self, angle: float, center: Optional["Point"] = None) -> "Point":
        if center == None: center = Point()
        p = self - center
        r = p.r()
        theta = angle - p.theta()

        return Point(
            center.x + (r * math.cos(theta)),
            center.y - (r * math.sin(theta))
        )
    
    # Point conversion:
    def as_tuple(self) -> tuple[float, float]:
        return self.x, self.y
    
    # creating Rectangle instances from Points:

    def corner(self, corner: "Point") -> "Rectangle":
        """answer a new Rectangle"""
        return Rectangle(
            self.x,
            self.y,
            corner.x,
            corner.y
        )

    def rectangle(self, point: "Point") -> "Rectangle":
        """answer a new Rectangle"""
        org = self.min(point)
        crn = self.max(point)
        return Rectangle(org.x, org.y, crn.x, crn.y)
    
    def extent(self, point: "Point") -> "Rectangle":
        """answer a new Rectangle"""
        crn = self + point
        return Rectangle(self.x, self.y, crn.x, crn.y)
    
# Rectangles ###########################################################
class Rectangle:
    # Rectangle instance creation:
    def __init__(self, left: float = 0, top: float = 0, right: float = 0, bottom: float = 0) -> None:
        self.init(Point(left, top), Point(right, bottom))

    def init(self, originPoint: Point, cornerPoint: Point):
        self.origin = originPoint
        self.corner = cornerPoint

    # Rectangle string representation: e.g. '[0@0 | 160@80]'
    def to_string(self) -> str:
        return "[" + str(self.origin) + " | " + str(self.extent()) + "]"
    
    def __str__(self) -> str:
        return self.to_string()
    
    # Rectangle copying:
    def copy(self) -> "Rectangle":
        return Rectangle(
            self.left(),
            self.top(),
            self.right(),
            self.bottom()
        )
    
    # Rectangle accessing - setting:
    def setTo(self, left: Optional[float] = None, top: Optional[float] = None,
              right: Optional[float] = None, bottom: Optional[float] = None):
        # note: all inputs are optional and can be omitted

        self.origin = Point(
            left if left is not None else self.left(),
            top if top is not None else self.top()
        )

        self.corner = Point(
            right if right is not None else self.right(),
            bottom if bottom is not None else self.bottom()
        )

    # Rectangle mutating

    def setExtent(self, point: "Point"):
        self.setWidth(point.x)
        self.setHeight(point.y)

    def setWidth(self, width: float):
        self.corner.x = self.origin.x + width

    def setHeight(self, height: float):
        self.corner.y = self.origin.y + height

    # Rectangle accessing - getting:

    def area(self) -> float:
        # requires width() and height() to be defined
        w = self.width()
        if w < 0:
            return 0
        
        return max(w * self.height(), 0)

    def bottom(self) -> float:
        return self.corner.y

    def bottomCenter(self) -> "Point":
        return Point(self.center().x, self.bottom())

    def bottomLeft(self) -> "Point":
        return Point(self.origin.x, self.corner.y)

    def bottomRight(self) -> "Point":
        return self.corner.copy()

    def boundingBox(self) -> "Rectangle":
        return self

    def center(self) -> "Point":
        return self.origin + (self.corner - self.origin) / 2

    def corners(self) -> list["Point"]:
        return [self.origin,
            self.bottomLeft(),
            self.corner,
            self.topRight()]

    def extent(self) -> "Point":
        return self.corner - self.origin

    def height(self) -> float:
        return self.corner.y - self.origin.y

    def left(self) -> float:
        return self.origin.x

    def leftCenter(self) -> "Point":
        return Point(self.left(), self.center().y)

    def right(self) -> float:
        return self.corner.x

    def rightCenter(self) -> "Point":
        return Point(self.right(), self.center().y)

    def top(self) -> float:
        return self.origin.y

    def topCenter(self) -> "Point":
        return Point(self.center().x, self.top())

    def topLeft(self) -> "Point":
        return self.origin

    def topRight(self) -> "Point":
        return Point(self.corner.x, self.origin.y)

    def width(self) -> float:
        return self.corner.x - self.origin.x

    def position(self) -> "Point":
        return self.origin
    
    # Rectangle comparison:
    def __eq__(self, rect) -> bool:
        return self.origin == rect.origin and self.corner == rect.corner

    def abs(self) -> "Rectangle":
        newOrigin = self.origin.abs()
        newCorner = self.corner.max(newOrigin)
        return newOrigin.corner(newCorner)

    # Rectangle functions:

    def insetBy(self, delta: Point | float) -> "Rectangle":
        result = Rectangle()
        result.origin = self.origin + delta
        result.corner = self.corner - delta
        return result

    def expandBy(self, delta: Point | float) -> "Rectangle":
        result = Rectangle()
        result.origin = self.origin - delta
        result.corner = self.corner + delta
        return result

    def growBy(self, delta) -> "Rectangle":
        # delta can be either a Point or a Number
        result = Rectangle()
        result.origin = self.origin.copy()
        result.corner = self.corner + delta
        return result

    def intersect(self, aRect: "Rectangle") -> "Rectangle":
        result = Rectangle()
        result.origin = self.origin.max(aRect.origin)
        result.corner = self.corner.min(aRect.corner)
        return result

    def merge(self, aRect: "Rectangle") -> "Rectangle":
        result = Rectangle()
        result.origin = self.origin.min(aRect.origin)
        result.corner = self.corner.max(aRect.corner)
        return result

    def mergeWith(self, aRect: "Rectangle") -> None:
        # mutates myself
        self.origin = self.origin.min(aRect.origin)
        self.corner = self.corner.max(aRect.corner)

    def round(self) -> "Rectangle":
        return self.origin.round().corner(self.corner.round())

    def spread(self) -> "Rectangle":
        # round me by applying floor() to my origin and ceil() to my corner
        # avoids artefacts on retina displays
        return self.origin.floor().corner(self.corner.ceil())

    def amountToTranslateWithin(self, aRect: "Rectangle") -> "Point":
        """
        Answer a Point, delta, such that self + delta is forced within
        aRectangle. when all of me cannot be made to fit, prefer to keep
        my topLeft inside. Taken from Squeak.
        """
        dx = 0
        dy = 0

        if self.right() > aRect.right():
            dx = aRect.right() - self.right()

        if self.bottom() > aRect.bottom():
            dy = aRect.bottom() - self.bottom()

        if (self.left() + dx) < aRect.left():
            dx = aRect.left() - self.left()

        if (self.top() + dy) < aRect.top():
            dy = aRect.top() - self.top()

        return Point(dx, dy)

    def regionsAround(self, aRect: "Rectangle") -> list["Rectangle"]:
        """
        answer a list of rectangles surrounding another one,
        use this to clip "holes"
        """

        regions = []
        if not self.intersects(aRect):
            return regions
        
        # left
        if aRect.left() > self.left():
            regions.append(
                Rectangle(
                    self.left(),
                    self.top(),
                    aRect.left(),
                    self.bottom()
                )
            )

        # above:
        if aRect.top() > self.top():
            regions.append(
                Rectangle(
                    self.left(),
                    self.top(),
                    self.right(),
                    aRect.top()
                )
            )

        # right:
        if (aRect.right() < self.right()):
            regions.append(
                Rectangle(
                    aRect.right(),
                    self.top(),
                    self.right(),
                    self.bottom()
                )
            )
        
        # below:
        if aRect.bottom() < self.bottom():
            regions.append(
                Rectangle(
                    self.left(),
                    aRect.bottom(),
                    self.right(),
                    self.bottom()
                )
            )

        return regions

    # Rectangle testing:

    def containsPoint(self, aPoint: "Point") -> bool:
        return self.origin <= aPoint and aPoint < self.corner

    def containsRectangle(self, aRect: "Rectangle"):
        return (aRect.origin > self.origin and
            aRect.corner < self.corner)

    def intersects(self, aRect: "Rectangle") -> bool:
        ro = aRect.origin
        rc = aRect.corner

        return ((rc.x >= self.origin.x) and
            (rc.y >= self.origin.y) and
            (ro.x <= self.corner.x) and
            (ro.y <= self.corner.y))

    def isNearTo(self, aRect: "Rectangle", threshold: float = 0):
        ro = aRect.origin
        rc = aRect.corner
        return ((rc.x + threshold >= self.origin.x) and
            (rc.y  + threshold >= self.origin.y) and
            (ro.x - threshold <= self.corner.x) and
            (ro.y - threshold <= self.corner.y))

    # Rectangle transforming:

    def scaleBy(self, scale: Union[Point, float]) -> "Rectangle":
        # scale can be either a Point or a scalar
        o = self.origin * scale
        c = self.corner * scale
        return Rectangle(o.x, o.y, c.x, c.y)

    def translateBy(self, delta: Union[Point, float]) -> "Rectangle":
        # delta can be either a Point or a number
        c = self.corner + delta
        o = self.origin + delta
        return Rectangle(o.x, o.y, c.x, c.y)

    # Rectangle converting:

    def asArray(self) -> list[float]:
        return [self.left(), self.top(), self.right(), self.bottom()]

    def asArray_xywh(self) -> list[float]:
        return [self.left(), self.top(), self.width(), self.height()]

class Node:
    # Node instance creation:

    def __init__(self, parent: Optional["Node"] = None, children: Optional[list["Node"]] = None):
        self.parent = parent
        self.children = children if children is not None else []

    # Node string represnetation: e.g. 'a Node[3]'

    def to_string(self) -> str:
        return f'a Node[{len(self.children)}]'
    
    def __str__(self) -> str:
        return self.to_string()
    
    # Node accessing:

    def add_child(self, aNode: "Node"):
        self.children.append(aNode)
        aNode.parent = self

    def add_child_first(self, aNode: "Node"):
        self.children.insert(0, aNode)
        aNode.parent = self

    def remove_child(self, aNode: "Node"):
        try:
            self.children.remove(aNode)
        except ValueError:
            return
        
    # Node functions:
    def root(self) -> "Node":
        if self.parent is None:
            return self
        return self.parent.root()
    
    def depth(self) -> int:
        if self.parent is None:
            return 0
        return self.parent.depth() + 1
    
    def all_children(self) -> list["Node"]:
        """includes myself"""
        result: list["Node"] = [self]
        for child in self.children:
            result.extend(child.all_children())
        return result
    
    def all_children_except(self, callback) -> list["Node"]:
        """includes myself, stops at nodes that satisfy the callback predicate"""
        result: list["Node"] = [self]
        if callback(self): return []

        for child in self.children:
            result.extend(child.all_children_except(callback))
        
        return result
    
    def for_all_children(self, function: Callable[["Node"]]):
        if len(self.children) > 0:
            for child in self.children:
                child.for_all_children(function)
        function(self)
    
    def any_child(self, predicate: Callable[["Node"], bool]):
        if predicate(self): return True
        for child in self.children:
            if child.any_child(predicate): return True
        return False
    
    def all_leafs(self) -> list["Node"]:
        result = []
        for child in self.all_children():
            if len(child.children) == 0:
                result.append(child)

        return result
    
    def all_parents(self) -> list["Node"]:
        result: list["Node"] = [self]
        if self.parent is not None:
            result.extend(self.parent.all_parents())
        return result
    
    def siblings(self) -> list["Node"]:
        if self.parent is None:
            return []
        return list(filter(lambda c: c is not self, self.parent.children))
    
    def parent_that_is_a(self, *classes: type) -> Optional["Node"]:
        """
        including myself
        Note: you can pass in multiple constructors to test for
        """
        for cls in classes:
            if isinstance(self, cls): return self
        
        if self.parent is None: return None
        return self.parent.parent_that_is_a(*classes)
    
    def parent_that_is_any_of(self, classes: list[type]) -> Optional["Node"]:
        """deprecated, use parent_that_is_a instead"""
        return self.parent_that_is_a(*classes)
    
    def child_that_is_a(self, *classes: type) -> Optional["Node"]:
        """
        including myself
        Note: you can pass in multiple constructors to test for
        """
        for cls in classes:
            if isinstance(self, cls): return self
        
        if len(self.children) == 0: return None
        for child in self.children:
            hit = child.child_that_is_a(*classes)
            if hit: return hit
        return None


BLACK = Color()
WHITE = Color(255, 255, 255)
CLEAR = Color(0, 0, 0, 0)
ZERO = Point()