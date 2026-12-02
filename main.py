"""Entry point for Pokemon x Brotato (480x270 GBA/DS Pixel Edition)."""
from src.game import PokemonBrotatoGame


def main() -> None:
    game = PokemonBrotatoGame()
    game.run()


if __name__ == "__main__":
    main()
