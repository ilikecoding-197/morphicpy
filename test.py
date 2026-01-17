import morphic
from random import randint

def randcolor() -> morphic.Color:
    return morphic.Color(randint(0, 255), randint(0, 255), randint(0, 255))

def randpoint() -> morphic.Point:
    return morphic.Point(randint(0, 1000), randint(0, 1000))

print(randcolor(), randpoint())