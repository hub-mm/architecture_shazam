// ./client/src/components/ModelGallery.jsx
import React from "react";
import ModelWithActions from "./ModelWithActions";
import './ImageGallery.css';


export default function ModelGallery({ models, onReload }) {
    if (!models.length) return <p>No Models generated yet.</p>;

    return (
        <div className="gallery-grid">
            {models.map(m => (
                <div key={m.id} className="gallery-item">
                    <ModelWithActions
                        id={m.id}
                        url={m.url}
                        filename={m.filename}
                        onDeleted={onReload}
                    />
                </div>
            ))}
        </div>
    );
}
