from ui.game import run_game


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--prueba-visual", action="store_true", help="Abrir vistas con datos de ejemplo.")
    run_game(preview=parser.parse_args().prueba_visual)
