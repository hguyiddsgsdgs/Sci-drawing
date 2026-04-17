"""HTTP API server for scientific plotting."""

import io
import json
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd

from core.plotter import PlotConfig, ScientificPlotter
from core.utils import auto_select_chart_type
from charts.architecture import (
    create_architecture_diagram,
    create_architecture_diagram_from_template,
    list_architecture_templates,
)

# Initialize FastAPI app
app = FastAPI(
    title="Scientific Plotting API",
    description="HTTP API for scientific data visualization and architecture diagrams",
    version="1.0.0"
)

# Add CORS middleware to allow cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize plotter
plotter = ScientificPlotter(enable_cache=True)


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Scientific Plotting API",
        "version": "1.0.0",
        "endpoints": {
            "create_chart": "POST /create_chart - Create a chart from data",
            "create_from_template": "POST /create_from_template - Create chart from template",
            "auto_chart": "POST /auto_chart - Auto-select and create chart",
            "create_architecture": "POST /create_architecture - Create architecture diagram",
            "list_chart_types": "GET /list_chart_types - List available chart types",
            "list_templates": "GET /list_templates - List available templates",
            "list_styles": "GET /list_styles - List available styles",
            "list_architecture_templates": "GET /list_architecture_templates - List architecture templates",
            "docs": "GET /docs - Interactive API documentation"
        }
    }


@app.post("/create_chart")
async def create_chart(
    file: UploadFile = File(...),
    chart_type: str = Form(...),
    title: Optional[str] = Form(None),
    xlabel: Optional[str] = Form(None),
    ylabel: Optional[str] = Form(None),
    style: str = Form("default"),
    figsize_width: float = Form(10),
    figsize_height: float = Form(6),
    dpi: int = Form(300),
    format: str = Form("png"),
    interactive: bool = Form(False),
):
    """Create a chart from uploaded data file."""
    try:
        # Read uploaded file
        content = await file.read()

        # Determine file type and load data
        if file.filename.endswith('.csv'):
            data = pd.read_csv(io.BytesIO(content))
        elif file.filename.endswith(('.xlsx', '.xls')):
            data = pd.read_excel(io.BytesIO(content))
        elif file.filename.endswith('.json'):
            data = pd.read_json(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format. Use CSV, Excel, or JSON.")

        # Create plot config
        config = PlotConfig(
            chart_type=chart_type,
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
            style=style,
            figsize=(figsize_width, figsize_height),
            dpi=dpi,
            interactive=interactive,
        )

        # Create chart (pass DataFrame directly, not BytesIO)
        fig = plotter.create_chart(data, config)

        # Save to bytes
        buf = io.BytesIO()
        if interactive and format == "html":
            fig.fig.write_html(buf)
            media_type = "text/html"
        else:
            # Save matplotlib figure to BytesIO
            if hasattr(fig.fig, 'savefig'):
                fig.fig.savefig(buf, format=format, dpi=dpi, bbox_inches='tight')
            else:
                fig.save(buf, format=format, dpi=dpi)
            media_type = f"image/{format}"

        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename=chart.{format}"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create_from_template")
async def create_from_template(
    file: UploadFile = File(...),
    template_name: str = Form(...),
    format: str = Form("png"),
    dpi: int = Form(300),
):
    """Create a chart from a predefined template."""
    try:
        # Read uploaded file
        content = await file.read()

        # Load data
        if file.filename.endswith('.csv'):
            data = pd.read_csv(io.BytesIO(content))
        elif file.filename.endswith(('.xlsx', '.xls')):
            data = pd.read_excel(io.BytesIO(content))
        elif file.filename.endswith('.json'):
            data = pd.read_json(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")

        # Create chart from template (pass DataFrame directly)
        fig = plotter.create_from_template(template_name, data)

        # Save to bytes
        buf = io.BytesIO()
        if hasattr(fig.fig, 'savefig'):
            fig.fig.savefig(buf, format=format, dpi=dpi, bbox_inches='tight')
        else:
            fig.save(buf, format=format, dpi=dpi)
        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type=f"image/{format}",
            headers={"Content-Disposition": f"attachment; filename=chart.{format}"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/auto_chart")
async def auto_chart(
    file: UploadFile = File(...),
    style: str = Form("default"),
    format: str = Form("png"),
    dpi: int = Form(300),
):
    """Automatically select and create appropriate chart based on data."""
    try:
        # Read uploaded file
        content = await file.read()

        # Load data
        if file.filename.endswith('.csv'):
            data = pd.read_csv(io.BytesIO(content))
        elif file.filename.endswith(('.xlsx', '.xls')):
            data = pd.read_excel(io.BytesIO(content))
        elif file.filename.endswith('.json'):
            data = pd.read_json(io.BytesIO(content))
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")

        # Auto-select chart type
        chart_type = auto_select_chart_type(data)

        # Create config
        config = PlotConfig(chart_type=chart_type, style=style)

        # Create chart (pass DataFrame directly)
        fig = plotter.create_chart(data, config)

        # Save to bytes
        buf = io.BytesIO()
        if hasattr(fig.fig, 'savefig'):
            fig.fig.savefig(buf, format=format, dpi=dpi, bbox_inches='tight')
        else:
            fig.save(buf, format=format, dpi=dpi)
        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type=f"image/{format}",
            headers={
                "Content-Disposition": f"attachment; filename=chart.{format}",
                "X-Chart-Type": chart_type
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create_architecture")
async def create_architecture(
    description: str = Form(...),
    figsize_width: float = Form(12),
    figsize_height: float = Form(8),
    style: str = Form("transformer"),
    dpi: int = Form(300),
    format: str = Form("pdf"),
):
    """Create architecture diagram from natural language or JSON description."""
    try:
        # Parse description if it's JSON
        try:
            desc = json.loads(description)
        except:
            desc = description

        # Create diagram
        fig = create_architecture_diagram(
            description=desc,
            figsize=(figsize_width, figsize_height),
            style=style,
            dpi=dpi,
            format=format,
        )

        # Save to bytes
        buf = io.BytesIO()
        fig.savefig(buf, format=format, dpi=dpi, bbox_inches='tight')
        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type=f"image/{format}",
            headers={"Content-Disposition": f"attachment; filename=architecture.{format}"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create_architecture_from_template")
async def create_architecture_from_template(
    template_name: str = Form(...),
    figsize_width: float = Form(12),
    figsize_height: float = Form(8),
    dpi: int = Form(300),
    format: str = Form("pdf"),
    template_params: Optional[str] = Form(None),
):
    """Create architecture diagram from predefined template."""
    try:
        # Parse template params if provided
        params = {}
        if template_params:
            try:
                params = json.loads(template_params)
            except:
                raise HTTPException(status_code=400, detail="Invalid template_params JSON")

        # Create diagram
        fig = create_architecture_diagram_from_template(
            template_name=template_name,
            figsize=(figsize_width, figsize_height),
            output_path=None,
            dpi=dpi,
            **params,
        )

        # Save to bytes
        buf = io.BytesIO()
        fig.savefig(buf, format=format, dpi=dpi, bbox_inches='tight')
        buf.seek(0)

        return StreamingResponse(
            buf,
            media_type=f"image/{format}",
            headers={"Content-Disposition": f"attachment; filename=architecture.{format}"}
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/list_chart_types")
async def list_chart_types():
    """List all available chart types."""
    return JSONResponse(content={
        "chart_types": plotter.list_chart_types()
    })


@app.get("/list_templates")
async def list_templates():
    """List all available templates."""
    return JSONResponse(content={
        "templates": plotter.list_templates()
    })


@app.get("/list_styles")
async def list_styles():
    """List all available styles."""
    return JSONResponse(content={
        "styles": plotter.list_styles()
    })


@app.get("/list_architecture_templates")
async def list_arch_templates():
    """List all available architecture templates."""
    return JSONResponse(content={
        "templates": list_architecture_templates()
    })


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "scientific-plotting-api"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
