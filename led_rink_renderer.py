"""Hardware-neutral 64x32 hockey rink renderer."""

import math

WIDTH = 64
HEIGHT = 32

BLACK = (0, 0, 0)
WHITE = (180, 180, 180)
RED = (255, 0, 0)
BLUE = (0, 70, 255)
CYAN = (0, 220, 255)
YELLOW = (255, 220, 0)
ORANGE = (255, 90, 0)


class LEDRinkRenderer:
    def __init__(self):
        self.width = WIDTH
        self.height = HEIGHT

    def blank_frame(self):
        return [
            [BLACK for _ in range(WIDTH)]
            for _ in range(HEIGHT)
        ]

    @staticmethod
    def rink_to_pixel(x, y):
        """Map NHL rink coordinates to the 64x32 LED canvas."""
        px = round(2 + (x + 100) * 59 / 200)
        py = round(2 + (42 - y) * 27 / 84)
        return (
            max(0, min(WIDTH - 1, px)),
            max(0, min(HEIGHT - 1, py)),
        )

    @staticmethod
    def set_pixel(frame, x, y, color):
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            frame[y][x] = color

    def line(self, frame, x0, y0, x1, y1, color):
        """Draw a line between pixel coordinates."""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        error = dx - dy

        while True:
            self.set_pixel(frame, x0, y0, color)

            if x0 == x1 and y0 == y1:
                break

            twice_error = 2 * error

            if twice_error > -dy:
                error -= dy
                x0 += sx

            if twice_error < dx:
                error += dx
                y0 += sy

    def rink_line(self, frame, x0, y0, x1, y1, color):
        p0 = self.rink_to_pixel(x0, y0)
        p1 = self.rink_to_pixel(x1, y1)
        self.line(frame, *p0, *p1, color)

    def circle(self, frame, cx, cy, radius, color):
        steps = max(12, radius * 8)

        for i in range(steps):
            angle = 2 * math.pi * i / steps
            x = round(cx + radius * math.cos(angle))
            y = round(cy + radius * math.sin(angle))
            self.set_pixel(frame, x, y, color)

    def draw_rink(self, frame):
        # Rink boundary
        self.rink_line(frame, -96, -38, 96, -38, WHITE)
        self.rink_line(frame, -96, 38, 96, 38, WHITE)
        self.rink_line(frame, -96, -38, -96, 38, WHITE)
        self.rink_line(frame, 96, -38, 96, 38, WHITE)

        # Center red line and blue lines
        self.rink_line(frame, 0, -38, 0, 38, RED)
        self.rink_line(frame, -25, -38, -25, 38, BLUE)
        self.rink_line(frame, 25, -38, 25, 38, BLUE)

        # Center and end-zone faceoff circles.
        # Use pixel-space radii so all five circles are symmetrical.
        faceoff_circles = (
            (0, 0, 4, BLUE),
            (-69, 22, 3, RED),
            (-69, -22, 3, RED),
            (69, 22, 3, RED),
            (69, -22, 3, RED),
        )

        for rink_x, rink_y, pixel_radius, color in faceoff_circles:
            cx, cy = self.rink_to_pixel(rink_x, rink_y)
            self.circle(frame, cx, cy, pixel_radius, color)

            # Faceoff dot at the exact center of each circle.
            self.set_pixel(frame, cx, cy, color)

        # Goal lines and small goal markers
        for goal_x in (-89, 89):
            self.rink_line(frame, goal_x, -38, goal_x, 38, RED)
            gx, gy = self.rink_to_pixel(goal_x, 0)
            self.set_pixel(frame, gx, gy, YELLOW)

        return frame

    def render(self, path=None, progress=1.0, goal_flash=False):
        """Return a 64x32 frame, optionally drawing a puck path.

        path: sequence of NHL (x, y) coordinate pairs.
        progress: animation progress from 0.0 to 1.0.
        goal_flash: highlight the final path point.
        """
        frame = self.blank_frame()
        self.draw_rink(frame)

        if not path:
            return frame

        points = [
            self.rink_to_pixel(float(x), float(y))
            for x, y in path
            if x is not None and y is not None
        ]

        if not points:
            return frame

        # Draw the complete route in dim cyan.
        for start, end in zip(points, points[1:]):
            self.line(frame, *start, *end, CYAN)

        # Find the puck's current location along the route.
        progress = max(0.0, min(1.0, float(progress)))
        segment_lengths = []

        for start, end in zip(points, points[1:]):
            segment_lengths.append(
                math.hypot(end[0] - start[0], end[1] - start[1])
            )

        total_length = sum(segment_lengths)

        if total_length == 0:
            puck_x, puck_y = points[-1]
        else:
            remaining = progress * total_length
            puck_x, puck_y = points[0]

            for index, length in enumerate(segment_lengths):
                start = points[index]
                end = points[index + 1]

                if remaining <= length:
                    fraction = remaining / max(length, 1e-9)
                    puck_x = round(
                        start[0] + (end[0] - start[0]) * fraction
                    )
                    puck_y = round(
                        start[1] + (end[1] - start[1]) * fraction
                    )
                    break

                remaining -= length
                puck_x, puck_y = end

        puck_color = ORANGE if goal_flash else YELLOW
        self.set_pixel(frame, puck_x, puck_y, puck_color)

        # Make the goal location stand out during the scoring flash.
        if goal_flash:
            gx, gy = points[-1]
            self.set_pixel(frame, gx, gy, ORANGE)
            self.set_pixel(frame, gx - 1, gy, ORANGE)
            self.set_pixel(frame, gx + 1, gy, ORANGE)
            self.set_pixel(frame, gx, gy - 1, ORANGE)
            self.set_pixel(frame, gx, gy + 1, ORANGE)

        return frame
