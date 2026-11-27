import pygame


def run_game():
    pygame.display.init()
    try:
        screen = pygame.display.set_mode((960, 640))
        pygame.display.set_caption("General P Tardo")
        clock = pygame.time.Clock()

        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return

            screen.fill((32, 36, 44))
            pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.quit()
