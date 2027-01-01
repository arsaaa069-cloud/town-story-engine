"""Ready poses. A pose is {joint: (raise, side, turn)} in degrees; raise + = forward / look up. Copy one and change it: dict(REST, Head=(-10, 0, 0))"""
REST = {"Right Arm": (6, 0, -5), "Left Arm": (6, 0, 5)}
HOLD = {"Right Arm": (20, 0, 0), "Left Arm": (4, 0, 4)}                                   # one hand on the umbrella
KREST = {"Right Arm": (6, 0, -10), "Left Arm": (6, 0, 10)}
WIDE = {"Right Arm": (10, 0, -34), "Left Arm": (10, 0, 34), "Head": (4, 0, 0)}             # power flows out
HAND = {"Right Arm": (78, 0, 6), "Left Arm": (4, 0, 8), "Head": (-6, 0, 0)}                # one hand held out
UP = {"Right Arm": (150, 0, 0), "Left Arm": (4, 0, 4)}                                    # one arm to the sky
LOW = {"Head": (-16, 0, 0), "Torso": (-3, 0, 0), "Right Arm": (4, 0, -4), "Left Arm": (4, 0, 4)}      # looks down
POINT = {"Right Arm": (84, 0, 0), "Left Arm": (8, 0, 14), "Head": (-10, 0, 0)}
LEAN = {"Torso": (-16, 0, 0), "Head": (-14, 0, 0), "Right Arm": (30, 0, -14), "Left Arm": (24, 0, 14)}      # a giant bends down
ROAR = {"Torso": (8, 0, 0), "Head": (6, 0, 0), "Right Arm": (40, 0, -50), "Left Arm": (40, 0, 50)}
BACKOFF = {"Torso": (10, 0, 0), "Head": (4, 0, 0), "Right Arm": (52, 0, -34), "Left Arm": (46, 0, 34)}      # scared, hands up
