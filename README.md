# Congressional Proceedings Parser

A Flask web application for browsing and analyzing U.S. Congressional Record articles using the Congress.gov API and OpenAI GPT.

## Features

- Browse daily congressional proceedings by volume and issue
- Filter articles by section (Senate, House, Daily Digest, Extension of Remarks)
- Load and display formatted text of congressional articles
- AI-powered 5W1H analysis (Who, What, When, Where, Why, How)
- Docker support for easy deployment

## Quick Start

### Prerequisites

- Python 3.10+
- [Congress.gov API key](https://api.congress.gov/sign-up/) (free)
- [OpenAI API key](https://platform.openai.com/api-keys)

### Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/f1r3h053/proceedingparser-20251208.git
   cd proceedingparser-20251208
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Create a `.env` file with your API keys:
   ```env
   CONGRESS_API_KEY=your_congress_api_key_here
   OPENAI_API_KEY=your_openai_api_key_here
   FLASK_PORT=5001
   ```

4. Run the application:
   ```bash
   python app.py
   ```

5. Open your browser to `http://localhost:5001`

### Docker Deployment

Build the image:
```bash
docker build -t proceedingparser .
```

Run locally for testing (access at `http://localhost`):
```bash
docker run -d -p 80:80 \
  -e CONGRESS_API_KEY=your_key \
  -e OPENAI_API_KEY=your_key \
  proceedingparser
```

For production deployment, run the same command on your server and access via your domain or server IP.

## Configuration

Before deploying to production, update the CORS origins in `app.py` (lines 61-72) with your domain.

## API Endpoints

- `GET /api/daily-congressional-record` - Fetch congressional articles
- `GET /api/formatted-text` - Retrieve article text
- `POST /api/analyze-text` - Perform AI analysis on text

## License

MIT License
