FROM node:20

# Set working directory
WORKDIR /app

# Copy package files first to leverage Docker cache
COPY package.json package-lock.json* ./

# Install dependencies (prioritizing lockfile)
RUN npm ci || npm install

# Copy the rest of the frontend source code
COPY . .

# Open Vite default port
EXPOSE 5173

# Force rebuild of esbuild to match native binaries
RUN npm rebuild esbuild

# Start Vite server
CMD ["npm", "run", "dev", "--", "--host"]
