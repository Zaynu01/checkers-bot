
"""
OtherStuff
----------
Miscellaneous helpers, currently only a welcome banner and instructions.
"""
class OtherStuff:
    @staticmethod
    def PrintWelcome():
        print("Welcome to Checkers! You play as White (w/W). Bot is Black (b/B).")
        print("Input your moves using the required prompts:")
        print("  StartingMoveLocation(X|Y) then TargetingMoveLocation(X|Y).")
        print("Rules enforced: diagonal dark squares only, mandatory captures, multi-jumps, and promotions.")
