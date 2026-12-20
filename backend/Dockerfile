FROM eclipse-temurin:26-jdk AS build
WORKDIR /app
COPY build.gradle settings.gradle ./
COPY src ./src
RUN apt-get update && apt-get install -y --no-install-recommends curl unzip \
    && curl -fsSL https://services.gradle.org/distributions/gradle-9.8.2-bin.zip -o /tmp/gradle.zip \
    && unzip -q /tmp/gradle.zip -d /opt \
    && /opt/gradle-9.8.2/bin/gradle bootJar --no-daemon -x test \
    && rm -rf /tmp/gradle.zip /var/lib/apt/lists/*

FROM eclipse-temurin:26-jre
WORKDIR /app
COPY --from=build /app/build/libs/*.jar app.jar
ENV SPRING_PROFILES_ACTIVE=prod
ENV PORT=8080
ENV TZ=Asia/Seoul
EXPOSE 8080
ENTRYPOINT ["java", "-Duser.timezone=Asia/Seoul", "-Djava.security.egd=file:/dev/./urandom", "-Xmx256m", "-XX:MaxMetaspaceSize=128m", "-XX:+UseSerialGC", "-jar", "app.jar"]
