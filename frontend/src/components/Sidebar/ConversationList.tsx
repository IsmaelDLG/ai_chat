import { useEffect } from 'react'
import useConversationsStore from "../../state/conversationsStore"
import { ConversationItem } from './ConversationItem'


function ConversationList() {
    const getAllConversations = useConversationsStore((state) => state.getAll)
    const setCurrentConversation = useConversationsStore((state) => state.set)
    const conversations = useConversationsStore((state) => state.conversations)
    const currentId = useConversationsStore((state) => state.current?.id)

    useEffect(() => {
        getAllConversations()
    }, [getAllConversations])

    const handleOnSelectConversation = (id: number) => {
        setCurrentConversation(id)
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
