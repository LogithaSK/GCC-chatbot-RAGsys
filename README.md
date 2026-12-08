# GCC Public Grievance Chatbot (GCC Assist)

**An AI-powered information assistant for the Greater Chennai
Corporation (GCC) Public Grievance Redressal (PGR) system.**

GCC Assist is designed to help residents find clear, concise answers to
common public-grievance questions using a configured grievance FAQ
knowledge base. It uses retrieval-augmented generation (RAG) so that
answers are grounded in the project's available information rather than
relying only on a language model's general knowledge.

> **Project scope:** GCC Assist is an information assistant. It answers
> questions using the configured knowledge base; it does not file
> complaints, check live complaint-ticket status, contact departments,
> or execute actions on a resident's behalf.

## Table of contents

-   [Project overview](#project-overview)
-   [Goals](#goals)
-   [Features](#features)
-   [How it works](#how-it-works)
-   [Technology stack](#technology-stack)
-   [Project structure](#project-structure)
-   [Prerequisites](#prerequisites)
-   [Setup and run](#setup-and-run)
-   [Configuration](#configuration)
-   [Knowledge base](#knowledge-base)
-   [Voice input](#voice-input)
-   [Accuracy and limitations](#accuracy-and-limitations)
-   [Privacy and security](#privacy-and-security)
-   [Development and contribution](#development-and-contribution)
-   [License](#license)

## Project overview

Residents often need to understand which service or department handles
an issue, what process to follow, and where to find relevant grievance
information. Finding the right information can take time, especially
when the information is spread across different FAQs and service
categories.

GCC Assist provides a conversational interface for asking questions
about GCC public services and grievance procedures. The application
retrieves relevant information from its configured FAQ knowledge base
and uses a language model to produce a readable response.

The project is intended to make public-service information easier to
access through a simple chat interface.

## Goals

-   Make GCC grievance-related information easier to find.
-   Provide concise, understandable answers to frequently asked
    questions.
-   Ground answers in the configured knowledge base.
-   Avoid inventing complaint statuses or unsupported procedures.
-   Record questions that the chatbot cannot answer so they can be
    reviewed and considered for future knowledge-base improvements.
-   Provide both text interaction and a voice-input experience as it is
    developed.

## Features

### Knowledge-base question answering

-   Answers questions using the configured GCC grievance FAQ knowledge
    base.
-   Uses semantic retrieval to find relevant FAQ content.
-   Uses a language model to formulate a natural-language response based
    on retrieved information.
-   Supports questions across the service categories represented in the
    knowledge base.

### Conversational interface

-   Chat-style question and answer experience.
-   Conversation/session context for follow-up questions.
-   Recent conversation navigation, where enabled by the frontend.
-   Text input remains available as the primary interaction method.

### Unanswered-question capture

When a question cannot be answered reliably from the available
information, the chatbot should respond transparently rather than
inventing an answer. Unanswered or unsupported questions can be recorded
in MySQL for later review and potential knowledge-base updates.

### Voice input --- under development

The planned voice workflow is:

**Record → Transcribe → Review/Edit → Send**

-   The user explicitly taps the microphone to start recording.
-   Tapping again stops recording.
-   The recorded audio is transcribed.
-   The transcript is placed in an editable field.
-   The user reviews and corrects the text.
-   The user manually sends the corrected question to the chatbot.

The intended interface uses one microphone control and does not
continuously listen. Voice input must not submit a transcript
automatically. The existing text-chat and answer-generation flow remains
the same.

## How it works

At a high level, a question follows this flow:

1.  The resident enters a question in the web interface (or supplies a
    reviewed voice transcript).
2.  The frontend sends the question to the FastAPI backend.
3.  The backend searches the configured FAQ knowledge base using the
    retrieval layer.
4.  Relevant FAQ content is provided to the language model as context.
5.  The backend returns a concise answer based on the retrieved
    information.
6.  If the question cannot be answered from the available knowledge, the
    system responds with an appropriate limitation message and can
    record the unanswered question for review.

``` text
Resident
   |
   v
GCC Assist Web Interface
   |  Text question / reviewed voice transcript
   v
FastAPI Backend
   |
   v
Knowledge Retrieval (ChromaDB)
   |
   v
Relevant FAQ Context
   |
   v
Local LLM via Ollama
   |
   v
Answer / Unable-to-answer response
   |
   v
Web Interface

Unanswered questions --------------------> MySQL
```

The diagram is a conceptual overview. Exact module names, endpoint
paths, and deployment details depend on the current project
configuration.

## Technology stack

The project has been developed around the following technologies:

  -----------------------------------------------------------------------
  Layer                   Technology              Purpose
  ----------------------- ----------------------- -----------------------
  Frontend                React                   Chat user interface

  Frontend tooling        Vite                    Development server and
                                                  frontend build

  Backend                 Python, FastAPI         API and application
                                                  logic

  Language model runtime  Ollama                  Local model execution

  Language model          Qwen family             Response generation

  Retrieval               ChromaDB                Vector-based FAQ
                                                  retrieval

  Database                MySQL                   Storage for unanswered
                                                  questions and related
                                                  records

  Speech input            Browser/local           Voice transcription
                          speech-recognition      (under development)
                          experiments             
  -----------------------------------------------------------------------

Model names, embedding models, package versions, and database schema
should be taken from the project's current configuration files; they may
differ between development environments.

## Project structure

The repository may evolve as development continues. The main project
areas are expected to include:

``` text
GCC-PGR-Chatbot/
├── backend/              # FastAPI application and backend services
├── frontend/             # React + Vite user interface
├── knowledge_base/       # Source FAQ documents and processed knowledge data
├── README.md
├── start.bat             # Windows startup helper, if included
└── start.sh              # Linux/macOS startup helper, if included
```

Use the actual repository tree as the source of truth if folder or file
names differ.

## Prerequisites

Install the tools required by the components you intend to run:

-   Git
-   Python (use the version supported by the backend's dependency files)
-   Node.js and npm
-   Ollama
-   MySQL Server
-   The model(s) configured by the project

The backend and frontend may have separate dependency files. Follow
those files rather than assuming package versions.

## Setup and run

The exact commands can vary with the repository version and local
configuration. The following is a general development setup; check the
scripts and dependency files in the repository before running it.

### 1. Clone the repository

``` bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd <REPOSITORY_DIRECTORY>
```

### 2. Configure Ollama

Install and start Ollama, then download the language and embedding
models specified by the project configuration.

For example, if your configuration uses Qwen 2.5 7B:

``` bash
ollama pull qwen2.5:7b
```

Pull the embedding model specified by the retrieval configuration as
well. The model used for embeddings must match the model expected by the
application.

### 3. Configure MySQL

-   Install and start MySQL Server.
-   Create a database for the application.
-   Create a dedicated application user with only the permissions it
    needs.
-   Configure the database connection using environment variables.
-   Apply the schema or initialization steps provided by the backend, if
    present.

Do not commit database passwords or production credentials.

### 4. Set up the backend

Open a terminal in the backend directory:

``` bash
cd backend
python -m venv .venv
```

Activate the environment:

**Windows Command Prompt**

``` cmd
.venv\Scripts\activate
```

**Windows PowerShell**

``` powershell
.\.venv\Scripts\Activate.ps1
```

**Linux/macOS**

``` bash
source .venv/bin/activate
```

Install dependencies using the dependency file present in the
repository. If it is `requirements.txt`:

``` bash
python -m pip install -r requirements.txt
```

Configure the required environment variables, then start the backend
using the command documented by the application. A common FastAPI
development command is:

``` bash
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The import path may differ; use the actual FastAPI application module in
the repository.

### 5. Set up the frontend

Open another terminal:

``` bash
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite in your browser. The frontend API
base URL must point to the backend address configured for your
environment.

### 6. Verify the application

-   Confirm Ollama is running and the configured models are available.
-   Confirm MySQL is reachable using the backend's configured
    connection.
-   Confirm the backend starts without errors.
-   Confirm the frontend can reach the backend.
-   Ask a question that is covered by the FAQ knowledge base.
-   Ask an unsupported question and verify that the application handles
    it transparently.

If the repository includes startup scripts such as `start.bat` or
`start.sh`, inspect and use the appropriate script where applicable.

## Configuration

Configuration is environment-specific. Check the backend and frontend
source for the exact variable names required by your checkout.

Common configuration categories include:

  -----------------------------------------------------------------------
  Configuration                       Description
  ----------------------------------- -----------------------------------
  Ollama host/base URL                Address of the local Ollama service

  Chat model                          Ollama model used to generate
                                      responses

  Embedding model                     Model used to create FAQ embeddings

  ChromaDB location                   Persistent storage location for the
                                      vector database

  MySQL host and port                 Database connection details

  MySQL database name                 Application database

  MySQL username/password             Application database credentials

  Frontend API URL                    FastAPI backend address

  CORS origins                        Frontend origins permitted by the
                                      backend
  -----------------------------------------------------------------------

Create a local `.env` file if the application expects one. Use an
example environment file if the repository provides it.

**Never commit `.env` files, API keys, passwords, database dumps
containing personal information, or other secrets.** Add local
environment files and generated data to `.gitignore` as appropriate.

## Knowledge base

The chatbot's answers depend on the quality, coverage, and correctness
of its configured FAQ knowledge base.

The knowledge-base workflow may include:

1.  Maintaining source FAQ documents.
2.  Processing FAQs into a structured format.
3.  Adding metadata such as category, subcategory, keywords, and
    identifiers.
4.  Generating embeddings.
5.  Indexing the processed FAQs in ChromaDB.
6.  Testing retrieval with representative questions and paraphrases.

When updating the knowledge base:

-   Preserve source references and FAQ identifiers.
-   Avoid duplicate or contradictory entries.
-   Validate processed data before rebuilding the index.
-   Test exact questions, paraphrases, spelling variations, and
    unsupported questions.
-   Keep the source documents and processed data consistent.

Do not assume that a language model can compensate for missing or
incorrectly retrieved FAQ content. Retrieval quality is a core part of
answer accuracy.

## Voice input

Voice input is an additional way to compose a question; it should use
the same chatbot question-submission path as text input.

The intended interaction is tap-to-record, tap-to-stop, transcribe,
review/edit, and manually send. Continuous listening and automatic
submission are not part of the selected design.

Browser on-device speech recognition was explored during development.
The standard English model was reported available in the tested Chrome
environment, but preliminary transcripts contained word substitutions.
Offline operation, browser compatibility, and recognition accuracy must
be validated in the actual integrated application before this feature is
described as production-ready.

## Accuracy and limitations

-   Answers are limited by the content and quality of the configured
    knowledge base.
-   The chatbot does not have verified access to live complaint-ticket
    status unless a separately implemented and authorised integration
    provides it.
-   The chatbot should not invent complaint IDs, status updates,
    department actions, or official procedures.
-   A response generated by an AI model should be checked against
    official GCC information for important decisions.
-   Speech recognition can mishear place names, department names, and
    similar-sounding words. Users must be able to review and correct
    transcripts before sending.
-   Availability of local models and browser speech-recognition features
    depends on the user's operating system, browser, hardware, and
    installed models.

## Privacy and security

-   Keep database credentials and other secrets out of source control.
-   Restrict database access to the permissions required by the
    application.
-   Do not expose private backend configuration or credentials in
    frontend code.
-   Obtain microphone permission only when the user chooses to record.
-   Make recording state clear and stop/release the microphone when
    recording ends.
-   Explain clearly if an implementation sends audio or text to an
    external service.
-   Avoid storing unnecessary personal or sensitive information in logs.

## Development and contribution

Contributions and improvements are welcome.

A useful contribution process:

1.  Fork the repository.
2.  Create a feature branch.
3.  Make a focused change.
4.  Run the relevant frontend/backend checks.
5.  Test both supported and unsupported questions where retrieval or
    response behaviour changes.
6.  Open a pull request describing the change, test evidence, and any
    configuration updates.

For changes affecting answers, include representative test questions and
expected behaviour. For changes affecting the knowledge base, include
the source of the information and validation performed.

## License

No license is specified in this README. Add a `LICENSE` file before
presenting the repository as open source. Without a license, public
visibility on GitHub does not automatically grant permission for others
to reuse, modify, or distribute the code.
