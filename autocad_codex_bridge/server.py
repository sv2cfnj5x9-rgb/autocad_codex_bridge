from __future__ import annotations

import os
import threading
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator


Point3 = tuple[float, float, float]


class AutoCADCommand(BaseModel):
    action: Literal[
        "health",
        "connect",
        "new_document",
        "open_document",
        "save",
        "save_as",
        "add_layer",
        "set_current_layer",
        "draw_line",
        "draw_circle",
        "draw_rectangle",
        "add_text",
        "zoom_extents",
        "command",
    ]
    visible: bool = True
    file_name: str | None = None
    layer: str | None = None
    start: Point3 | None = None
    end: Point3 | None = None
    center: Point3 | None = None
    corner: Point3 | None = None
    insert: Point3 | None = None
    radius: float | None = Field(default=None, gt=0)
    width: float | None = Field(default=None, gt=0)
    height: float | None = Field(default=None, gt=0)
    text: str | None = None
    command: str | None = None

    @field_validator("layer")
    @classmethod
    def validate_layer(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("layer cannot be empty")
        return value


class AutoCADBridge:
    def __init__(self) -> None:
        self.dry_run = os.getenv("AUTOCAD_BRIDGE_DRY_RUN", "1") == "1"
        self.prog_id = os.getenv("AUTOCAD_PROG_ID", "AutoCAD.Application")
        self._lock = threading.Lock()

    def execute(self, cmd: AutoCADCommand) -> dict[str, Any]:
        if cmd.action == "health":
            return {"ok": True, "dry_run": self.dry_run, "prog_id": self.prog_id}

        if self.dry_run:
            return {"ok": True, "dry_run": True, "would_execute": cmd.model_dump()}

        with self._lock:
            return self._execute_com(cmd)

    def _execute_com(self, cmd: AutoCADCommand) -> dict[str, Any]:
        pythoncom, win32 = self._import_com()
        pythoncom.CoInitialize()
        try:
            app = self._get_or_create_app(win32, visible=cmd.visible)

            if cmd.action == "connect":
                return {
                    "ok": True,
                    "action": "connect",
                    "visible": bool(app.Visible),
                    "version": str(app.Version),
                    "caption": str(app.Caption),
                    "prog_id": self.prog_id,
                }

            if cmd.action == "new_document":
                doc = app.Documents.Add()
                app.ActiveDocument = doc
                return {"ok": True, "action": cmd.action, "document": str(doc.Name)}

            if cmd.action == "open_document":
                self._require_file_name(cmd)
                doc = app.Documents.Open(cmd.file_name)
                app.ActiveDocument = doc
                return {"ok": True, "action": cmd.action, "document": str(doc.Name)}

            doc = self._active_document(app)

            if cmd.action == "save":
                doc.Save()
                return {"ok": True, "action": cmd.action, "document": str(doc.Name)}

            if cmd.action == "save_as":
                self._require_file_name(cmd)
                doc.SaveAs(cmd.file_name)
                return {"ok": True, "action": cmd.action, "file_name": cmd.file_name}

            if cmd.action == "add_layer":
                layer = self._ensure_layer(doc, self._require_layer(cmd))
                return {"ok": True, "action": cmd.action, "layer": str(layer.Name)}

            if cmd.action == "set_current_layer":
                layer = self._ensure_layer(doc, self._require_layer(cmd))
                doc.ActiveLayer = layer
                return {"ok": True, "action": cmd.action, "layer": str(layer.Name)}

            if cmd.action == "draw_line":
                self._require_points(cmd, "start", "end")
                entity = doc.ModelSpace.AddLine(self._point(win32, cmd.start), self._point(win32, cmd.end))
                self._apply_layer(doc, entity, cmd.layer)
                entity.Update()
                return {"ok": True, "action": cmd.action, "handle": str(entity.Handle)}

            if cmd.action == "draw_circle":
                if cmd.center is None or cmd.radius is None:
                    raise HTTPException(status_code=422, detail="center and radius are required.")
                entity = doc.ModelSpace.AddCircle(self._point(win32, cmd.center), cmd.radius)
                self._apply_layer(doc, entity, cmd.layer)
                entity.Update()
                return {"ok": True, "action": cmd.action, "handle": str(entity.Handle)}

            if cmd.action == "draw_rectangle":
                if cmd.corner is None or cmd.width is None or cmd.height is None:
                    raise HTTPException(status_code=422, detail="corner, width, and height are required.")
                entity = self._draw_rectangle(doc, win32, cmd.corner, cmd.width, cmd.height)
                self._apply_layer(doc, entity, cmd.layer)
                entity.Update()
                return {"ok": True, "action": cmd.action, "handle": str(entity.Handle)}

            if cmd.action == "add_text":
                if not cmd.text or cmd.insert is None:
                    raise HTTPException(status_code=422, detail="text and insert are required.")
                text_height = cmd.height or 100.0
                entity = doc.ModelSpace.AddText(cmd.text, self._point(win32, cmd.insert), text_height)
                self._apply_layer(doc, entity, cmd.layer)
                entity.Update()
                return {"ok": True, "action": cmd.action, "handle": str(entity.Handle)}

            if cmd.action == "zoom_extents":
                app.ZoomExtents()
                return {"ok": True, "action": cmd.action}

            if cmd.action == "command":
                if not cmd.command:
                    raise HTTPException(status_code=422, detail="command is required.")
                doc.SendCommand(cmd.command if cmd.command.endswith("\n") else cmd.command + "\n")
                return {"ok": True, "action": cmd.action, "command": cmd.command}

            raise HTTPException(status_code=400, detail=f"Unsupported action: {cmd.action}")
        finally:
            pythoncom.CoUninitialize()

    @staticmethod
    def _import_com() -> tuple[Any, Any]:
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise HTTPException(status_code=500, detail="pywin32 is not installed. Run: pip install pywin32") from exc
        return pythoncom, win32com.client

    def _get_or_create_app(self, win32: Any, visible: bool) -> Any:
        try:
            app = win32.GetActiveObject(self.prog_id)
        except Exception:
            try:
                app = win32.Dispatch(self.prog_id)
            except Exception:
                try:
                    app = win32.Dispatch("AutoCAD.Application")
                except Exception as exc:
                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "Unable to start or connect to AutoCAD through COM. "
                            "Start AutoCAD manually, or set AUTOCAD_PROG_ID to your installed COM ProgID."
                        ),
                    ) from exc
        app.Visible = visible
        return app

    @staticmethod
    def _active_document(app: Any) -> Any:
        try:
            return app.ActiveDocument
        except Exception as exc:
            raise HTTPException(status_code=409, detail="No active AutoCAD document. Run new_document or open_document first.") from exc

    @staticmethod
    def _point(win32: Any, value: Point3) -> Any:
        return win32.VARIANT(0x2000 | 0x0005, [float(value[0]), float(value[1]), float(value[2])])

    @staticmethod
    def _poly_points(win32: Any, values: list[float]) -> Any:
        return win32.VARIANT(0x2000 | 0x0005, values)

    def _ensure_layer(self, doc: Any, layer_name: str) -> Any:
        try:
            return doc.Layers.Item(layer_name)
        except Exception:
            return doc.Layers.Add(layer_name)

    def _apply_layer(self, doc: Any, entity: Any, layer_name: str | None) -> None:
        if not layer_name:
            return
        layer = self._ensure_layer(doc, layer_name)
        entity.Layer = layer.Name

    def _draw_rectangle(self, doc: Any, win32: Any, corner: Point3, width: float, height: float) -> Any:
        x, y, _z = corner
        points = [
            float(x),
            float(y),
            float(x + width),
            float(y),
            float(x + width),
            float(y + height),
            float(x),
            float(y + height),
        ]
        polyline = doc.ModelSpace.AddLightWeightPolyline(self._poly_points(win32, points))
        polyline.Closed = True
        return polyline

    @staticmethod
    def _require_file_name(cmd: AutoCADCommand) -> None:
        if not cmd.file_name:
            raise HTTPException(status_code=422, detail="file_name is required.")

    @staticmethod
    def _require_layer(cmd: AutoCADCommand) -> str:
        if not cmd.layer:
            raise HTTPException(status_code=422, detail="layer is required.")
        return cmd.layer

    @staticmethod
    def _require_points(cmd: AutoCADCommand, *names: str) -> None:
        missing = [name for name in names if getattr(cmd, name) is None]
        if missing:
            raise HTTPException(status_code=422, detail=f"Missing required point(s): {', '.join(missing)}")


app = FastAPI(title="AutoCAD Codex Bridge")
bridge = AutoCADBridge()


@app.get("/health")
async def health() -> dict[str, Any]:
    return bridge.execute(AutoCADCommand(action="health"))


@app.post("/execute")
async def execute(command: AutoCADCommand) -> dict[str, Any]:
    return bridge.execute(command)
