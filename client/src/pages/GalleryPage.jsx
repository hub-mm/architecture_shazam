// ./client/src/pages/GalleryPage.jsx
import React, { lazy, Suspense } from 'react';
import { Link } from 'react-router-dom';
import ImageGallery from '../components/ImageGallery';
import { useMyImages } from '../hooks/loadMyImages';
import { useMyModels } from '../hooks/loadMyModels';
import "./GalleryPage.css";

const ModelGallery = lazy(() => import('../components/ModelGallery'));

export default function GalleryPage({ user }) {
    const { images, loadingImages, reloadImages } = useMyImages(Boolean(user));
    const { models, loadingModels, reloadModels } = useMyModels(Boolean(user));

    if (user === undefined) return <p>Checking your session…</p>;
    if (!user) {
        return <p>Please <Link to="/login">log in</Link> to view your gallery.</p>;
    }

    return (
        <div className="gallery-page">
            {!loadingImages && images.length > 0 && (
                <details className="gallery-area" open>
                    <summary>Image Gallery</summary>
                    <div className="gallery-content">
                        <ImageGallery images={images} onReload={reloadImages} />
                    </div>
                </details>
            )}

            {!loadingModels && models.length > 0 && (
                <details className="gallery-area" open>
                    <summary>Model Gallery</summary>
                    <div className="gallery-content">
                        <Suspense fallback={<p>Loading 3D gallery…</p>}>
                            <ModelGallery models={models} onReload={reloadModels} />
                        </Suspense>
                    </div>
                </details>
            )}

            {!loadingImages && !images.length && !loadingModels && !models.length && (
                <p>No images or models yet.</p>
            )}
        </div>
    );
}
