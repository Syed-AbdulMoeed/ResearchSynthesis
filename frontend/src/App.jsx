import { useState } from 'react'
import './App.css'
import TopSelector from './components/TopSelector'
import Body from './components/Body'
import axios from 'axios'

function makeAPIcall () {

}

function App() {
  const [view, setView] = useState("papers") 
  return (
    <div className='app'>
        
        <TopSelector updateView={setView}/>
        <Body view={view} />
    </div>
  )
}
export default App
