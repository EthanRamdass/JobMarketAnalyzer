# Step 1: build the React app
FROM node:22-alpine AS build
WORKDIR /app
COPY my-react-app/package.json my-react-app/package-lock.json ./
RUN npm ci
COPY my-react-app/ .
RUN npm run build

# Step 2: serve the built files with nginx
FROM nginx:stable-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
