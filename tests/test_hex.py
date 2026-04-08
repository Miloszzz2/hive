from game.hex import Hex

def test_axial_to_cube():
    h = Hex(1, 2)
    x,y,z = h.cube
    assert x == 1
    assert y == -3
    assert z == 2
    assert x+y+z == 0

def test_cube_incorrect_coordinates():
    try:
        Hex.from_cube(1, 2, 3)
        assert False, "Expected an assertion error for invalid coordinates"
    except AssertionError:
        pass

def test_cube_to_axial():
    h = Hex.from_cube(1, -3, 2)
    assert h.q == 1
    assert h.r == 2
    assert h.q + (-h.q - h.r) + h.r == 0

def test_cube_to_axial_to_cube():
    h1 = Hex(1, 2)
    x,y,z = h1.cube
    h2 = Hex.from_cube(x,y,z)
    assert h1 == h2

def test_addition():
    h1 = Hex(1, 2)
    h2 = Hex(3, 4)
    result = h1 + h2
    assert result == Hex(4, 6)

def test_subtraction():
    h1 = Hex(5, 6)
    h2 = Hex(2, 3)
    result = h1 - h2
    assert result == Hex(3, 3)

def test_scalar_multiplication():
    h = Hex(2, 3)
    result = (h.q * 2, h.r * 2)
    assert result == (4, 6)

def test_add_neutral_element():
    h = Hex(1, 2)
    neutral = Hex(0, 0)
    result = h + neutral
    assert result == Hex(1, 2)

def test_distance():
    h1 = Hex(0, 0)
    h2 = Hex(3, 4)
    assert h1.distance_to(h2) == 7
    assert h2.distance_to(h1) == 7
    assert h1.distance_to(h1) == 0

def test_neighbors():
    h = Hex(0, 0)
    neighbors = h.get_neighbors()
    expected_neighbors = [
        Hex(1, 0), Hex(1, -1), Hex(0, -1),
        Hex(-1, 0), Hex(-1, 1), Hex(0, 1)
    ]
    assert set(neighbors) == set(expected_neighbors)

def test_equality_and_hashing():
    h1 = Hex(1, 2)
    h2 = Hex(1, 2)
    h3 = Hex(2, 3)
    assert h1 == h2
    assert h1 != h3
    assert hash(h1) == hash(h2)
    assert hash(h1) != hash(h3)

def test_directions_and_neighbors():
    h = Hex(0, 0)
    for i in range(6):
        direction = Hex.direction(i)
        neighbor = h + direction
        assert neighbor in h.get_neighbors()

def test_negative_coordinates_distance():
    h1 = Hex(-1, -2)
    h2 = Hex(3, 4)
    assert h1.distance_to(h2) == 10
    assert h2.distance_to(h1) == 10

def test_distance_across_origin():
    h1 = Hex(-2, -3)
    h2 = Hex(2, 3)
    assert h1.distance_to(h2) == 10
    assert h2.distance_to(h1) == 10

