from other_stuff import OtherStuff
from playing_the_game import PlayingTheGame

if __name__ == "__main__":
    OtherStuff.PrintWelcome()
    print("\nLaunching Checkers in GUI mode...")
    game = PlayingTheGame()
    game.StartGuiGame()
