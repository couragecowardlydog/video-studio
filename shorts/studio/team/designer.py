"""Thumbnail designer: generates a text-free 9:16 cover image through the `image` AI role."""
from ... import ai

STYLE = ("Vertical 9:16 cinematic cover image for a short documentary video. Photorealistic, dramatic light, "
         "one clear focal subject, strong contrast, generous empty space in the upper third for a title. "
         "No text, no letters, no logos, no real or identifiable people.")


def design(tracer, prompt, out_path):
    with tracer.span("agent.thumbnail", role="image") as span:
        result = ai.imager().image(f"{STYLE}\nScene: {prompt}")
        with open(out_path, "wb") as f:
            f.write(result.image)
        span.set(path=out_path, bytes=len(result.image))
    return out_path
