import axios, { type AxiosRequestConfig } from "axios";
import { getBaseURL } from "@/utils/config";

const instance = axios.create({
    baseURL: getBaseURL()
})

instance.interceptors.request.use((config) => {
    // insert authorisation
    const token = localStorage.getItem("access_token");
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
}, (err) => {
    return Promise.reject(err);
})

export const customInstance = <T>(
    config: AxiosRequestConfig,
    options?: AxiosRequestConfig,
): Promise<T> => instance.request({ ...config, ...options }).then(({ data }) => data);

export default instance;
