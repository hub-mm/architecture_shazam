// ./client/src/hooks/loadMyImages.jsx
import { useState, useEffect, useCallback } from "react";

export function useMyImages(enabled = true) {
    const [images, setImages] = useState([]);
    const [loadingImages, setLoadingImages] = useState(false);

    const reloadImages = useCallback(async () => {
        if (!enabled) {
            setImages([]);
            return;
        }
        setLoadingImages(true);
        try {
            const res = await fetch('/api/my_images', { credentials: 'include' });
            const json = await res.json();
            setImages(res.ok ? (json.images || []) : []);
        } finally {
            setLoadingImages(false);
        }
    }, [enabled]);

    useEffect(() => {
        reloadImages();
    }, [reloadImages]);

    return { images, loadingImages, reloadImages };
}
