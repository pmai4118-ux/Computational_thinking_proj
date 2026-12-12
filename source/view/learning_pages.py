"""Present the Java self-study flow using the existing app template system."""
from fastapi import APIRouter, Request
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Control.learning_path_controller import LearningPathController
from fastapi.responses import HTMLResponse

from source.view.pages import create_template_environment


def build_learning_pages_router(
    controller: LearningPathController | None = None, *, demo_mode_label: str | None = None,
) -> APIRouter:
    router = APIRouter(tags=["pages"])
    env = create_template_environment()

    @router.get("/learning-path", response_class=HTMLResponse)
    def learning_path_page(request: Request) -> HTMLResponse:
        preferred = controller.preferred(
            request.cookies.get(OWNER_COOKIE_NAME), getattr(request.state, "account_id", None),
        ) if controller else None
        template = env.get_template("learning_path.html")
        return HTMLResponse(template.render(demo_mode_label=demo_mode_label, preferred=preferred),
                            headers={"Cache-Control": "private, no-store"})

    return router
