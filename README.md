<img width="1278" height="599" alt="image" src="https://github.com/user-attachments/assets/f5866ddf-9313-4a08-8212-952413482f27" />

# GitReview

GitReview is an AI-powered code analysis tool that helps developers review and evaluate codebases. It provides automated scoring on readability, maintainability, performance, and overall quality using advanced language models.

## Features

- **File Upload Analysis**: Upload code files for instant AI-powered review
- **GitHub Repository Analysis**: Analyze entire repositories by providing a GitHub URL
- **Comprehensive Scoring**: Get scores for readability, maintainability, performance, and overall quality
- **Detailed Descriptions**: Receive detailed feedback and suggestions for improvement

## Tech Stack

### Backend
- **Flask**: Python web framework for the API server
- **OpenAI** (`gpt-4.1-mini` + `text-embedding-3-small`): analysis and embeddings
- **GitHub API**: For fetching repository contents
- **Flask-CORS**: Cross-origin resource sharing support

### Frontend
- **React**: JavaScript library for building user interfaces
- **Framer Motion**: Animation library for smooth interactions
- **React Snow Overlay**: Seasonal snow effect overlay

## How it works (RAG)

1. **Ingest**: repos are fetched as one zip (not per-file API calls). Only functional source is kept; docs, tests, lockfiles, media, binaries, vendored/minified/generated files are dropped. Any file type is accepted, as is a `.zip` upload.
2. **Chunk**: files are split into line-aligned sections at function/class boundaries (~1500 chars), each tagged `path:start-end`.
3. **Embed**: batched, parallel, and cached in SQLite by content hash, so re-reviewing a repo only embeds what changed.
4. **Retrieve**: numpy cosine search over several queries (architecture, security, performance, maintainability), merged round-robin with a per-file cap for diversity.
5. **Analyze**: the LLM scores the repo from the retrieved sections plus a file overview.

Limits: 150 MB archive, 500 KB per file, 12,000 chunks. Optional env: `CHAT_MODEL`, `EMBED_MODEL`, `EMBED_CACHE`.

## Prerequisites

- Python 3.8+
- Node.js 14+
- OpenAI API key
- GitHub Personal Access Token (optional, for higher rate limits)

## Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd gitreview
   ```

2. **Backend Setup:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

3. **Frontend Setup:**
   ```bash
   cd ../frontend
   npm install
   ```

## Configuration

1. **Create environment file for backend:**
   ```bash
   cd backend
   touch .env
   ```

2. **Add your API keys to `.env`:**
   ```
   OPENAI_API=your_openai_api_key_here
   GITHUB_TOKEN=your_github_token_here  # Optional
   ```

To point the frontend at a different backend, copy `frontend/.env.example` to `frontend/.env` and set `REACT_APP_API_URL` (default `http://127.0.0.1:5000`).

## Running the Application

1. **Start the Backend Server:**
   ```bash
   cd backend
   python server.py
   ```
   The backend will run on `http://127.0.0.1:5000`

2. **Start the Frontend (in a new terminal):**
   ```bash
   cd frontend
   npm start
   ```
   The frontend will run on `http://localhost:3000`

## Usage

1. Open your browser and navigate to `http://localhost:3000`
2. Choose between "File Upload" or "Repository URL" mode
3. For file upload: Select a code file to analyze
4. For repository analysis: Enter a GitHub repository URL
5. Click "Review" to get AI-powered analysis results

## API Endpoints

### POST /upload/
Upload a file for analysis.

**Request:** Multipart form data with `file` field containing the code file.

**Response:** JSON with analysis results.

### POST /analyze_repo/
Analyze a GitHub repository.

**Request:** JSON with `github_url` field.

**Response:** JSON with analysis results.

## Analysis Metrics

- **Overall Score**: Composite score from 0-100
- **Readability**: How easy the code is to read and understand
- **Maintainability**: How easy the code is to maintain and modify
- **Performance**: Code efficiency and optimization potential
- **Description**: Detailed AI-generated feedback

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request
