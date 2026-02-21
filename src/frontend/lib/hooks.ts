import { useState, useEffect, useRef } from "react";
import { Job, API_URL, User } from "./types";

export function useUser() {
    const [user, setUser] = useState<User | null>(null);
    const [authLoading, setAuthLoading] = useState(true);

    useEffect(() => {
        fetch(`${API_URL}/auth/me`, { credentials: "include" })
            .then(res => res.ok ? res.json() : Promise.reject())
            .then(data => {
                setUser(data);
                setAuthLoading(false);
            })
            .catch(() => {
                setUser(null);
                setAuthLoading(false);
            });
    }, []);

    const handleLogin = () => {
        window.location.href = `${API_URL}/auth/login`;
    };

    const handleLogout = () => {
        window.location.href = `${API_URL}/auth/logout`;
    };

    return { user, authLoading, isAuthenticated: !!user, handleLogin, handleLogout };
}

export function useJobPolling(initialJobId: string | null = null) {
    const [jobId, setJobId] = useState<string | null>(initialJobId);
    const [job, setJob] = useState<Job | null>(null);
    const [isLoading, setIsLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const pollInterval = useRef<NodeJS.Timeout | null>(null);

    const stopPolling = () => {
        if (pollInterval.current) {
            clearInterval(pollInterval.current);
            pollInterval.current = null;
        }
    };

    useEffect(() => {
        if (!jobId) {
            setJob(null);
            stopPolling();
            return;
        }

        setIsLoading(true);
        setError(null);

        const fetchStatus = async () => {
            try {
                const res = await fetch(`${API_URL}/jobs/${jobId}`, {
                    credentials: "include",
                });
                if (!res.ok) {
                    if (res.status === 404) throw new Error("Job not found");
                    throw new Error("Failed to fetch job status");
                }

                const data: Job = await res.json();
                setJob(data);

                // Stop polling if done
                if (["completed", "failed"].includes(data.status)) {
                    stopPolling();
                    setIsLoading(false);
                }
            } catch (err) {
                setError(err instanceof Error ? err.message : "Unknown error");
                stopPolling();
                setIsLoading(false);
            }
        };

        // Initial fetch
        fetchStatus();

        // Start polling (every 2 seconds)
        pollInterval.current = setInterval(fetchStatus, 2000);

        return () => stopPolling();
    }, [jobId]);

    return { job, isLoading, error, setJobId, stopPolling };
}
