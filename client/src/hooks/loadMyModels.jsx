// ./client/src/hooks/loadMyModels.jsx
import { useState, useEffect, useCallback } from "react";

export function useMyModels(enabled = true) {
    const [models, setModels] = useState([]);
    const [loadingModels, setLoadingModels] = useState(false);

    const reloadModels = useCallback(async () => {
        if (!enabled) {
            setModels([]);
            return;
        }
        setLoadingModels(true);
        try {
            const res = await fetch('/api/my_models', { credentials: 'include' });
            const json = await res.json();
            setModels(res.ok ? (json.models || []) : []);
        } finally {
            setLoadingModels(false);
        }
    }, [enabled]);

    useEffect(() => { reloadModels(); }, [reloadModels]);

    return { models, loadingModels, reloadModels };
}
