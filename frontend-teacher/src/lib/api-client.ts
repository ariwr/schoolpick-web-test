const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

type RequestOptions = RequestInit & {
    headers?: Record<string, string>;
};

async function fetchWithAuth(endpoint: string, options: RequestOptions = {}) {
    const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;

    const headers = {
        'Content-Type': 'application/json',
        ...(token && { Authorization: `Bearer ${token}` }),
        ...options.headers,
    };

    const response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers,
    });

    if (!response.ok) {
        // Attempt to parse error message
        let errorMessage = `API Error: ${response.status} ${response.statusText}`;
        try {
            const errorData = await response.json();
            if (errorData.detail) errorMessage = errorData.detail;
        } catch { }
        throw new Error(errorMessage);
    }

    // Handle 204 No Content
    if (response.status === 204) return null;

    return response.json();
}

export const apiClient = {
    get: <T>(endpoint: string, options?: RequestOptions) =>
        fetchWithAuth(endpoint, { ...options, method: 'GET' }) as Promise<T>,

    post: <T>(endpoint: string, data: any, options?: RequestOptions) =>
        fetchWithAuth(endpoint, { ...options, method: 'POST', body: JSON.stringify(data) }) as Promise<T>,

    put: <T>(endpoint: string, data: any, options?: RequestOptions) =>
        fetchWithAuth(endpoint, { ...options, method: 'PUT', body: JSON.stringify(data) }) as Promise<T>,

    delete: <T>(endpoint: string, options?: RequestOptions) =>
        fetchWithAuth(endpoint, { ...options, method: 'DELETE' }) as Promise<T>,
};
