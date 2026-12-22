import { useEffect } from 'react'
import useConversationsStore from "../../state/conversationsStore"
import { ConversationItem } from './ConversationItem'
import useUiStore from '../../state/uiStore'


function ConversationList() {
    const getAllConversations = useConversationsStore((state) => state.getAll)
    const setCurrentConversation = useConversationsStore((state) => state.set)
    const conversations = useConversationsStore((state) => state.conversations)
    const currentId = useConversationsStore((state) => state.current?.id)

    useEffect(() => {
        getAllConversations()
    }, [getAllConversations])

    const closeSidebar = useUiStore((state) => state.closeSidebar)

    const handleOnSelectConversation = (id: number) => {
        setCurrentConversation(id)
        // En móvil se cierra el panel para ver la conversación elegida
        closeSidebar()
    }

    return (
        <ul id="history" className="flex flex-col gap-1 p-3">
            {
                conversations.map((conversation) => (
                    <ConversationItem
                        key={conversation.id}
                        conversation={conversation}
                        isActive={conversation.id === currentId}
                        onSelect={handleOnSelectConversation}
                    />
                ))
            }
        </ul>
    )
}

export default ConversationList
