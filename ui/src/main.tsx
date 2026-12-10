import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { ChakraProvider } from '@chakra-ui/react'
import MainTheme from '@/themes/MainTheme';
import { configureStore } from '@reduxjs/toolkit'
import { Provider } from 'react-redux'
import universalReducer from '@/slices/UniversalState';
// import App from './App.tsx'

const store = configureStore({
    reducer: {
        universal: universalReducer
    }
})

createRoot(document.getElementById('root')!).render(
    <StrictMode>
        <Provider store={store}>
            <ChakraProvider value={MainTheme}>
                <p>hi</p>
            </ChakraProvider>
        </Provider>
    </StrictMode>,
)
