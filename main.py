import os

import gradio as gr

from src.agente import DaikokuAgent

agent = DaikokuAgent()


def handle_chat(message, history, documentos, archivos, progress=gr.Progress()):
    context = []

    if documentos and documentos.strip():
        docs = [part.strip() for part in documentos.splitlines() if part.strip()]
        agent.add_documents(docs)
        context.extend(docs)
        progress(None, desc=f"Agregando {len(docs)} fragmento(s) de texto académico...")

    if archivos:
        if not isinstance(archivos, (list, tuple)):
            archivos = [archivos]
        for index, archivo in enumerate(archivos, start=1):
            nombre = os.path.basename(os.fspath(archivo))
            progress(None, desc=f"Extrayendo texto de {nombre} ({index}/{len(archivos)})...")
            try:
                extracted_chunks = agent.ingest_file(os.fspath(archivo))
            except (OSError, ValueError) as exc:
                raise gr.Error(f"No se pudo procesar el archivo {nombre}: {exc}") from exc
            context.extend(extracted_chunks)
            progress(
                None,
                desc=f"{nombre}: extraídos e indexados {len(extracted_chunks)} fragmento(s).",
            )

    if not message or not message.strip():
        return "Escribe una pregunta académica para comenzar.", None

    answer = agent.answer(
        message,
        context=context or None,
        session_id="gradio-chat",
        progress_callback=lambda description: progress(None, desc=description),
    )
    return answer, None


def main():
    sample = [
        "Neural networks are computational models inspired by biological brains. They learn patterns from data by adjusting weights.",
        "Machine learning uses algorithms to detect patterns and make predictions from examples.",
    ]
    agent.add_documents(sample)

    archivos = gr.File(
        label="Archivos académicos (PDF, DOCX, Markdown, TXT, RST, CSV, XLSX, XLS, PPTX)",
        file_count="multiple",
        file_types=[".pdf", ".docx", ".md", ".txt", ".rst", ".csv", ".xlsx", ".xls", ".pptx"],
        type="filepath",
    )
    demo = gr.ChatInterface(
        fn=handle_chat,
        textbox=gr.Textbox(
            label="Consulta académica",
            placeholder="Escribe tu pregunta aquí...",
            lines=2,
            submit_btn="Enviar",
        ),
        additional_inputs=[
            gr.Textbox(
                label="Texto académico adicional",
                placeholder="Pega contenido académico aquí...",
                lines=6,
            ),
            archivos,
        ],
        additional_inputs_accordion="Material académico",
        additional_outputs=archivos,
        title="Daikoku Agent",
        description="Asistente académico con LangGraph, recuperación local y contexto externo de Wikipedia.",
        show_progress="full",
    )
    demo.launch(server_name="0.0.0.0", server_port=7860, max_file_size="20mb")


if __name__ == "__main__":
    main()
