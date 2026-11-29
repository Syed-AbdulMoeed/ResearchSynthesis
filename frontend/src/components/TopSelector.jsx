import './TopSelector.css'



// Define buttons?



function TopSelector (props) {

    // Pressing the button
    function call (val) {
        props.updateView(val)
    }


    // Button react
    function Button (props) {
        return (
            <input type='button' className='button' onClick={ () => call(props.view)}>
            </input>
        )
    }


    return  ( 
    <div className='top'>
        <Button view="Reports"/>
        <Button view="Run Pipeline"/>
        <Button view="Papers"/>
    </div>
  )
}

export default TopSelector