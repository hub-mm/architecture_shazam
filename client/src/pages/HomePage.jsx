// ./client/src/pages/HomePage.jsx
import React, { lazy, Suspense, useState } from 'react';
import { Link } from 'react-router-dom';
import DragDropUpload from '../components/DragDropUpload';
import SpotifySearch from '../components/SongSearch';
import StatusMessage from '../components/StatusInfo';
import ErrorStatusMessage from '../components/ErrorStatus';
import LatestImage from '../components/LatestImage';

import { useGenerate } from '../hooks/useGenerate';

import './HomePage.css';

const LatestModel = lazy(() => import('../components/LatestModel'));

export default function HomePage({ user }) {
    const [file, setFile] = useState(null);
    const [snippetInfo, setSnippetInfo] = useState(null);
    const [query, setQuery] = useState('');
    const [refreshKey, setRefreshKey] = useState(0);
    const [modelOpen, setModelOpen] = useState(false);
    const [option, setOption] = useState('house')

    const {
        status,
        errorStatus,
        isGenerating,
        generate,
        generateFromUrl
    } = useGenerate();

    const handleTrackLookup = (track) => {
        setQuery(track.title);
        setSnippetInfo(track);
        setFile(null);
    };

    const handleGenerateClick = async (type, option) => {
        const result = snippetInfo?.preview_url
            ? await generateFromUrl(type, option, snippetInfo)
            : await generate(type, option, { file, title: query });

        if (result) {
            setFile(null);
            setSnippetInfo(null);
            setQuery('');
            setRefreshKey(k => k + 1);
            if (type === 'model') setModelOpen(true);
        }
    };

    if (user === undefined) return <p>Checking your session…</p>;
    if (!user) {
        return (
            <div className="home-page">
                <p>Please <Link to="/login">log in</Link> to generate architecture.</p>
            </div>
        );
    }

    return (
        <div className="home-page">
            <div className="file-interaction-area">
                <div className="song-search-area">
                    <h2>Song Search</h2>
                    <SpotifySearch
                        value={query}
                        onChange={setQuery}
                        onResult={handleTrackLookup}
                    />
                </div>

                <div className="file-upload-area">
                    <h2>Song Upload</h2>
                    <DragDropUpload
                        onFileSelect={setFile}
                    />
                </div>
                <div className='select-area'>
                    <label className='title-selector'>Building Type:</label>
                    <select className='option-selector' value={option} onChange={e => setOption(e.target.value)}>
                        <option value="house">house</option>
                        <option value="skyscraper">skyscraper</option>
                        <option value="apartments">apartments</option>
                    </select>
                </div>
                <div className='btn-area'>
                    <button
                        onClick={() => handleGenerateClick('image', option)}
                        disabled={
                            (!file && !(snippetInfo?.preview_url)) ||
                            isGenerating
                        }
                        className="generate-button"
                    >
                        {isGenerating ? 'Generating…' : 'Generate Image'}
                    </button>
                    <button
                        onClick={() => handleGenerateClick('model', option)}
                        disabled={
                            (!file && !(snippetInfo?.preview_url)) ||
                            isGenerating
                        }
                        className="generate-button"
                    >
                        {isGenerating ? 'Generating…' : 'Generate Model'}
                    </button>
                </div>

                {errorStatus
                    ? <ErrorStatusMessage status={errorStatus} />
                    : <StatusMessage status={status} />
                }
            </div>
            <div className='latest-area'>
                <details className='view-generation' open>
                    <summary>Latest Image</summary>
                    <div>
                        <LatestImage key={refreshKey} />
                    </div>
                </details>
                <details
                    className='view-generation'
                    open={modelOpen}
                    onToggle={event => setModelOpen(event.currentTarget.open)}
                >
                    <summary>Latest Model</summary>
                    <div>
                        {modelOpen && (
                            <Suspense fallback={<p>Loading 3D viewer…</p>}>
                                <LatestModel key={refreshKey} />
                            </Suspense>
                        )}
                    </div>
                </details>
            </div>
        </div >
    );
}
