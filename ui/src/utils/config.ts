import type { EnvironmentConfig, Environment } from "@/types";

const config: EnvironmentConfig = {
    prodURL: 'https://finbot.prakhar.app',
    devURL: 'http://localhost:8000'
}

export function getEnvironment(): Environment {
    return import.meta.env.PROD ? 'production' : 'development'
}

export function getBaseURL(): string {
    const env = getEnvironment();
    return env === 'production' ? config.prodURL : config.devURL;
}

export function getConfig(): Readonly<EnvironmentConfig> {
    return Object.freeze({ ...config });
}
