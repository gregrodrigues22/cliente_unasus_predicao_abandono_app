import reflex as rx

config = rx.Config(
    app_name="abandono",
    telemetry_enabled=False,
    # Tema Radix em modo claro com destaque azul (pedido do Greg).
    plugins=[rx.plugins.RadixThemesPlugin(theme=rx.theme(
        appearance="light", accent_color="blue", gray_color="slate", radius="medium"))],
    disable_plugins=[rx.plugins.sitemap.SitemapPlugin],
)
